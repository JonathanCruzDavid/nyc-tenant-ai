# Developer guide

How to set this project up on a new machine, what works offline, where everything lives,
and the ideas behind it. (The README is the short version for visitors.)

---

## 1. Set up a new machine (do this while you have internet)

Needs **Python 3.13**, **Node.js 20+**, and **Git**.

```powershell
git clone https://github.com/JonathanCruzDavid/nyc-tenant-ai.git
cd nyc-tenant-ai

# Python (Windows PowerShell; on macOS/Linux: python3.13 -m venv .venv && source .venv/bin/activate)
py -3.13 -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements-dev.txt

# Frontend
cd web
npm install
cd ..
```

**Secrets.** `.env` is never in git. Create it from the template and fill it in from your password manager:

```powershell
copy .env.example .env        # macOS/Linux: cp .env.example .env
```

| Variable | Where it comes from | Needed for |
|---|---|---|
| `ANTHROPIC_API_KEY` | your **local** key (`nyc-tenant-ai-local`), never the production one | answering, evals |
| `DATABASE_URL` | Neon → project → Connect (pooled string) | search, evals, API |
| `NYSENATE_API_KEY` | legislation.nysenate.gov account | re-downloading laws only |

**Download the embedding model once** (about 65 MB, cached in `.models/`):

```powershell
python -c "import tenant_ai.config; from tenant_ai.embeddings import embed_query; embed_query('hi')"
```

**Check it works:**

```powershell
pytest                                   # 39 offline tests, no keys needed
python -m tenant_ai.ask "Can my landlord keep my deposit for normal wear and tear?" --retrieve-only   # free: search only
```

The `data/` folder (downloaded statutes) isn't in git, and you don't need it for normal work, because the
search index lives in the Neon database. You only need `data/` to rebuild the index
(`python -m tenant_ai.ingest` then `python -m tenant_ai.index`).

---

## 2. Working offline (e.g. on a plane)

Almost everything this app *does* needs the internet: Claude, the Neon database, the NY Senate API and Cloudflare.

**Works offline** (after the setup above):
- Reading and editing all code, `PLAN.md` and the eval files
- `pytest`: all 39 tests stub out the model, database and network
- Frontend `npm run lint`. `npm run dev`/`build` load the Geist font from Google, so they may need internet.

**Needs internet:** asking questions (CLI, API or website), running any `eval.*` script, ingest and index,
and the first download of the embedding model.

**Good offline tasks:**
1. **Write held-out questions** in `eval/holdout/raw_questions.txt`. Use renters' wording, not the statutes'
   (see `eval/holdout/README.md`). Best if collected from other people.
2. **Rewrite `PLAN.md` in your own voice** as `docs/experiments.md`: what you tried, what happened, what you
   learned. Reviewers noticed that it reads AI-written.
3. **Do the grader spot-check** in `eval/review/grader-check.md`: mark each verdict right or wrong.
4. **Study the concepts in section 5** until you can explain each one without notes.

---

## 3. Map of the code

### `tenant_ai/`: the app
| File | What it does |
|---|---|
| `nysenate.py` | Client for the NY Senate Open Legislation API (downloads statute trees). |
| `sources.py` | **Which** laws and sections are indexed, and citation URLs. |
| `nyc_code.py` | Parser for the NYC Administrative Code PDF. Off by default (`INCLUDE_CITY_LAW`); see the sources review in PLAN.md. |
| `chunking.py` | Cleans statute text, splits sections into ~1,500-character chunks with a citation header. |
| `ingest.py` | Step 1: download laws → `data/chunks.jsonl` + `data/sections.jsonl`. |
| `embeddings.py` | Local embedding model (`bge-small-en-v1.5` via fastembed). |
| `db.py` | Postgres schema (pgvector + full-text index), connections, connection pool. |
| `index.py` | Step 2: embed chunks and load them into Postgres. |
| `rewrite.py` | Claude Haiku turns a question into statute-style search queries. |
| `retrieve.py` | Hybrid search (vector + keyword), RRF fusion, and **section packing** (the core of retrieval). |
| `answer.py` | The system prompt, the Claude Opus call, and turning citations into `[n]` markers. |
| `topic.py` | Cheap Haiku check that declines off-topic questions before the expensive model. |
| `guards.py` | Abuse protections: client IP, rate limits, Postgres spend cap, concurrency, Turnstile, cache. |
| `monitor.py` | Per-request `ask_log` rows (outcome, tokens, cost, daily visitor code; never the question) and Discord webhook phone alerts. |
| `api.py` | FastAPI server: `POST /ask` streams the answer (Server-Sent Events). |
| `ask.py` | Command-line version of the whole pipeline. |
| `config.py` | Settings from `.env`. |

### `eval/`: measuring quality
| File | What it does |
|---|---|
| `questions.jsonl` | Test questions: expected sections, key facts, evidence phrases. |
| `run_retrieval.py` | **Free.** Did the needed statute text reach the model? |
| `run_answers.py` | **Costs money.** Answers each question and grades it with an LLM. Use `--dry-run` first, `--batch` for half price. |
| `check_grader.py` | Measures grader consistency and writes the human review sheet. |
| `experiment_*.py` | The retrieval experiments logged in PLAN.md. |
| `stats.py` | Wilson confidence intervals. |
| `holdout/` | Protocol and template for the held-out test. |
| `cache/` (not in git) | Saved answers, grades and rewrites, so reruns are free. |

### `web/`: the Next.js frontend
| File | What it does |
|---|---|
| `app/page.tsx` | The page layout. |
| `app/ask.tsx` | Question box, streaming answer, sources, the "I understand" checkbox. |
| `app/turnstile.tsx` | Cloudflare bot-check widget. |
| `lib/ask-stream.ts` | Reads the API's event stream. |
| `lib/sources.ts` | Source attribution text shown on the site. |
| `app/about`, `app/terms` | Sources page and Terms of Use. |
| `next.config.ts` | Security headers (CSP). |

### Other
`render.yaml` (backend deploy), `requirements*.txt` (pinned dependencies), `tests/`, and `PLAN.md` (every experiment with numbers).

---

## 4. How one question is answered

1. **Browser** (`web/app/ask.tsx`) sends the question and a Turnstile token to `POST /ask`.
2. **Guards** (`api.py` + `guards.py`): bot check → per-visitor limit → cache → global limit → concurrency → daily budget.
3. **In parallel:** `topic.py` checks the question is about housing, and `rewrite.py` writes up to 3 statute-style queries.
4. **Retrieval** (`retrieve.py`): for the question and each rewrite, vector search plus keyword search (top 20 chunks each), merged with RRF. Chunks are grouped into their statute sections and packed into ~24K characters. Long sections are trimmed to their best-matching parts.
5. **Answer** (`answer.py`): sections go to Claude Opus as `search_result` blocks, so the API returns which passage supports each sentence. Output is capped at 3,000 tokens.
6. **Stream back** to the browser: sources, then text as it's written, then the final answer with citations and cost.
7. **Settle** the real cost against the daily budget (worst case if the client disconnects).

---

## 5. Concepts to be able to explain (interview prep)

| Concept | One-line version | Where |
|---|---|---|
| **RAG** | Retrieve relevant text first, then have the model answer only from it. | whole pipeline |
| **Hybrid search** | Vector search finds meaning ("get my money back"); keyword search finds exact terms ("§ 7-108"). Use both. | `retrieve.py` |
| **Reciprocal Rank Fusion** | Merge ranked lists by summing 1/(60 + rank). It rewards items that several lists agree on, and needs no score tuning. | `reciprocal_rank_fusion()` |
| **Parent-document retrieval** | Search small chunks (precise), send the whole section they belong to (complete). | `retrieve_sections()` |
| **Query rewriting** | Renters and statutes use different words. A cheap model rewrites questions into legal terms (+7 questions of 40). | `rewrite.py` |
| **API-level citations** | `search_result` blocks make citations structural, so the model can't invent a section. | `answer.py` |
| **LLM-as-judge** | A model grades answers against key facts. Its weaknesses: noise, self-bias, needing a human check. | `eval/run_answers.py` |
| **Proxy metric validation** | A free retrieval metric was checked against paid answer grades (agreed 40/40) before being trusted. | PLAN.md |
| **Confidence intervals** | 36/40 = 90%, but the 95% range is 77–96%. Small samples need ranges. | `eval/stats.py` |
| **Overfitting the eval** | Tuning on the test set inflates scores. The answer is a held-out set. | `eval/holdout/` |
| **Denial of wallet** | Attacks that run up AI bills. Defense in depth: limits, caps, bot check, cache. | `guards.py` |
| **X-Forwarded-For spoofing** | The leftmost entry is client-controlled; trust only what your proxy appended. | `client_ip()` |
| **The disconnect bug** | A dropped connection refunded the reservation. Fixed by defaulting to the worst-case cost. | `Settlement` in `api.py` |

---

## 6. Everyday commands

```powershell
# Run the app locally (two terminals). The API allows the frontend's origin only.
$env:ALLOWED_ORIGINS="http://localhost:3000"; uvicorn tenant_ai.api:app --reload
cd web; npm run dev                       # http://localhost:3000

# Evaluate
python -m eval.run_retrieval              # free
python -m eval.run_answers --batch --dry-run   # shows the cost, spends nothing
python -m eval.run_answers --batch        # spends money: check the dry run first
```

**Things that cost money:** anything that calls Claude (asking questions, `eval.run_answers`,
`eval.check_grader`, uncached rewrites). Changing `SYSTEM_PROMPT`, retrieval settings or the indexed laws
invalidates saved answers, so the next answer eval regenerates them. Run `--dry-run` first.

**Changing which laws are indexed:** edit `tenant_ai/sources.py`, run `python -m tenant_ai.ingest`, then
`python -m tenant_ai.index` (this rebuilds the table the live site reads from), then run `python -m eval.run_retrieval`.

---

## 7. Deployment notes

- **Backend:** Render, from `render.yaml`. Secrets are set in Render's dashboard. Runs one worker, because the
  rate limits and cache are in memory. With `APP_ENV=production` it refuses to start if Turnstile, the hostnames,
  `TRUSTED_PROXY_HOPS` or the database are misconfigured.
- **Frontend:** Vercel, with Root Directory `web`, `NEXT_PUBLIC_API_URL` and `NEXT_PUBLIC_TURNSTILE_SITE_KEY`.
  `NEXT_PUBLIC_` values are built into the page, so change them and then redeploy.
- **Pushing to `main` deploys both.** Render rebuilds the API and Vercel rebuilds the site.
- **Daily budget:** `DAILY_BUDGET_USD` is 0.50, set in `render.yaml` (keep the dashboard value the same, or the
  next Blueprint sync resets it). The day is UTC, so it resets at 7 pm New York time (8 pm in summer).
- **Local web server shares the production database.** Running `uvicorn` locally reserves against the same
  `spend_daily` row. The CLI and evals don't touch it.
- **After the first deploy:** verify `TRUSTED_PROXY_HOPS` with a forged `X-Forwarded-For` request
  (see the security review in PLAN.md).
- **Production Anthropic key expires Jan 26, 2027.** It lives in the `nyc-tenant-ai-prod` workspace
  (monthly cap $6). Create a new key there before then, paste it into Render → Environment, then delete the old one.
- **Tracing a spend alert:** in Neon's SQL editor,
  `SELECT visitor, outcome, count(*), sum(cost_usd) FROM ask_log WHERE at > now() - interval '1 day' GROUP BY 1, 2 ORDER BY 4 DESC;`
  Rows are kept 30 days. Phone alerts need `DISCORD_WEBHOOK_URL` in Render (a webhook on a private Discord channel set to notify on all messages).
