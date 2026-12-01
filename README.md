# NYC Tenant AI

Ask questions about your rights as a New York City renter and get answers from the actual text of New York State law, with a citation for every claim.

> Legal information, not legal advice.

**Live demo: [nyc-tenant-ai.vercel.app](https://nyc-tenant-ai.vercel.app)** (a portfolio project; questions are limited per visitor and per day)

<!-- Demo GIF goes here: ![Asking a question and getting a cited answer](docs/demo.gif) -->

**Working on the code?** Setup on a new machine, what works offline, a map of the code, and the concepts behind it are in the [developer guide](docs/DEVELOPMENT.md).

## Results

Measured on the **public version** (42 sections of New York State law): 40 answerable questions plus 4 that the covered laws don't answer.

| Measure | Result (95% Wilson interval) |
|---|---|
| Answers containing every expected key fact | **36/40 = 90%** (77–96%) |
| Out-of-scope questions correctly declined | **4/4** (51–100%), with no invented rules |
| Answers with no unsupported legal claims | **39/44 = 89%** (76–95%) |
| Cost per question | ~6.5¢ live (Claude Opus 5.5); evals run on the Batch API at half price |

**How to read these numbers:**
- **This is a development set.** The same questions were used to tune retrieval and the grader, so the numbers are likely optimistic. A held-out set of outside questions, run once against a frozen version, is in progress ([protocol](eval/holdout/README.md)).
- **How questions were checked:** each question's expected facts and evidence phrases were checked against the statute text by the author.
- **Who grades the answers:** an LLM grader (Claude Haiku 5.5). On fact checks it agrees with itself 99% of the time across repeated runs. A model-assisted audit of 88 of its verdicts found 85 correct, including all 16 fact verdicts ([review](eval/review/grader-check.md)). A human audit is pending.
- **All four misses are retrieval misses.** In each one, the relevant section never reached the model. A free retrieval check ("did every needed piece of statute text arrive?") agreed with the paid answer grades on all 40 questions, and its labels were fixed before that run. So retrieval changes can be screened at no cost before paying for answers.

**Like-for-like progress** on the original 24 questions: **18/24 → 24/24** fully correct, from the first version (top-5 chunks) to the current pipeline. The grader prompt was also revised in between, so treat this as indicative.

Every experiment, including the ones that didn't help, is logged with counts in [PLAN.md](PLAN.md#results-log). Sample sizes are small (one question = 2.5–4 points), so these are directional:
- **Hybrid search vs vector-only:** top result from the right section 17/24 vs 14/24 (9-section corpus).
- **Cross-encoder rerankers:** all three tested scored at or below plain hybrid on statute text, so reranking is off.
- **Larger embedding models:** none of the 3 compared delivered more answer text than the 67 MB model, which matters for cheap hosting.
- **Whole sections instead of chunks:** answer text reached the model for 23/24 vs 19/24 questions.
- **Query rewriting into statutory vocabulary:** retrieval coverage on 40 questions went from 28/40 to 35/40.

## Coverage

**Live: 42 sections of New York State law**, from the NY Senate Open Legislation API:
- **NY General Obligations Law:** security deposits
- **NY Real Property Law:** Good Cause Eviction, renewal and non-renewal notices, roommates, subletting, retaliation, receipts, bed bugs, fees, habitability, and more
- **NY Real Property Actions and Proceedings Law:** eviction notices, lockouts

**Built but off: NYC Administrative Code** (Housing Maintenance Code, Rent Stabilization Law, unlawful eviction, FARE Act; 45 more sections). The only current copies are published under terms that restrict republishing without permission, and the openly licensed copy found is years out of date. It stays off (`INCLUDE_CITY_LAW=false`) until reuse is cleared. The parser and evaluation support it, and turning it on is one re-index.

## Abuse protection

A public AI endpoint is a target for "denial of wallet" (OWASP LLM10: Unbounded Consumption) and for being used as a free general-purpose AI. Protections, each covered by tests (`tests/test_api.py`) and checked live:

| Threat | Protection |
|---|---|
| Flooding from one visitor | 10 questions/hour per visitor, keyed on the IP added by the trusted proxy. A forged `X-Forwarded-For` is ignored. |
| Bots rotating many IPs | Cloudflare Turnstile token verified server-side; 60 questions/hour across all visitors |
| Running up the bill | $0.50 daily spend cap stored in Postgres: atomic, survives restarts (verified: 10 concurrent reserves against a 3-request budget → exactly 3). Behind it, the production key sits in its own Anthropic workspace capped at $6/month, and the account has no auto-reload, so the card is never charged automatically. |
| Very long, expensive answers | Output capped at 3,000 tokens (the longest real answer was 2,103). Worst case per question went from ~$0.37 to ~$0.12. |
| Using it as a free AI ("ignore your instructions…") | A Haiku topic check, run in parallel with query rewriting, declines off-topic requests before the expensive model. It passed 61/61 tenant questions, including misspelled ones, and blocked 7/7 off-topic or jailbreak prompts. |
| Repeated questions | Cached in memory for 24h under a one-way hash. A repeat costs $0 and takes ~0.4s instead of ~15s. |
| Tracing a spike to its source | Each request is logged to Postgres with outcome, tokens, cost and a daily visitor code (an HMAC of the IP, not reversible; never the question), kept 30 days. Phone alerts through a Discord webhook, capped at 20/day, plus one when the daily budget runs out. |
| Oversized requests, bursts | 4 KB body limit, at most 4 answers in progress, 500-character questions |
| Leaking internals | Generic error messages, no API docs endpoint, `/health` shows no spend figures, keys only on the server |

## How it works
1. **Ingest:** pulls state statutes from the NY Senate Open Legislation API. Optional city law comes from a PDF export of the NYC Administrative Code (`tenant_ai/nyc_code.py`, off by default). Text is split into chunks that each carry their own citation breadcrumb.
2. **Index:** embeds chunks with a local model (`bge-small-en-v1.5`) into Postgres with pgvector, plus a full-text index.
3. **Rewrite:** Claude Haiku turns the renter's question into up to 3 searches phrased the way a statute would put it.
4. **Retrieve:** runs keyword and vector search for the question and each rewrite, merged with Reciprocal Rank Fusion. Matching chunks are expanded to their statute sections and packed into a ~24K-character budget; long sections are trimmed to their most relevant parts.
5. **Answer:** Claude Opus answers only from those sections, and the citations come back through the API (`search_result` blocks), not from text the model writes.
6. **Evaluate:** `eval/` has the question set with verified evidence phrases, retrieval and answer evaluations, an LLM grader checked for consistency, and cost controls: answer and grade caching, `--dry-run` cost estimates, and `--batch`.

## How it's deployed

```mermaid
flowchart LR
    U["Browser"] -- "page" --> V["Vercel<br/>Next.js frontend"]
    U -- "question + bot-check token" --> R["Render<br/>FastAPI, 1 worker"]
    R -- "verify token" --> T["Cloudflare Turnstile"]
    R -- "search" --> N[("Neon Postgres<br/>pgvector + full text<br/>spend cap, request log")]
    R -- "rewrite + topic check" --> H["Claude Haiku"]
    R -- "answer from statute text" --> O["Claude Opus"]
    R -.->|"alerts"| D["Discord"]
```

- **Frontend** on Vercel. It holds no secrets, only the public bot-check site key and the API address.
- **API** on Render's free plan, deployed from [`render.yaml`](render.yaml). All production keys live only here. In production it refuses to start if the bot check, allowed hostnames, proxy setting or database are missing.
- **Database** on Neon: the search index, the daily spend counter and the request log.
- **Monitoring:** each request is a row in `ask_log` (no question text), and a Discord alert goes out per question and when the daily budget runs out.

What deployment day taught (details in [PLAN.md](PLAN.md#results-log)): Neon closes idle connections, so the pool now checks each one before use. A free push service rate-limited by IP failed on Render's shared IPs, so alerts moved to a Discord webhook.

## Setup
Needs Python 3.13 and Node.js 20+. Full guide: [docs/DEVELOPMENT.md](docs/DEVELOPMENT.md).

```bash
# macOS / Linux
python3.13 -m venv .venv && source .venv/bin/activate
pip install -r requirements-dev.txt
cp .env.example .env     # then fill in the Postgres URL and Anthropic key (NY Senate key only to re-download laws)
```
```powershell
# Windows PowerShell
py -3.13 -m venv .venv; .\.venv\Scripts\Activate.ps1
pip install -r requirements-dev.txt
copy .env.example .env
```

## Run
```bash
python -m tenant_ai.nyc_code path/to/newyorkcity-ny.pdf   # one time: extract the NYC Administrative Code PDF (optional)
python -m tenant_ai.ingest     # download state statutes, parse city code -> data/
python -m tenant_ai.index      # embed + load into Postgres
python -m tenant_ai.ask "How warm does my landlord have to keep my apartment at night?" --show-passages
pytest                         # 39 offline tests: no keys, network or money

uvicorn tenant_ai.api:app --reload        # web API on http://127.0.0.1:8000 (POST /ask streams the answer)

python -m eval.run_retrieval              # free: retrieval coverage
python -m eval.run_answers --batch --dry-run   # what an answer eval would cost
```
