# NYC Tenant AI: Project Plan

An assistant that answers NYC renters' questions ("Can my landlord keep my deposit for normal wear and tear?") using the actual text of New York law. Every answer cites the exact section it relies on, and the assistant says so when the law it has doesn't cover the question.

It provides legal information, not legal advice. That line appears in the app.

---

## How a question gets answered

```
                 ┌──────────────── INGEST (offline, re-run when laws change) ───────────────┐
 NY Senate       │  fetch statute    clean +          embed chunks        store in          │
 Open Leg API ──►│  sections (JSON) ─► split into ───► (local model) ────► Postgres          │
                 │                    chunks                               text + vector +   │
                 │                                                         keyword index     │
                 └───────────────────────────────────────────────────────────────────────────┘

                 ┌──────────────── ASK (every question) ────────────────────────────────────┐
 "Can my         │  1. keyword search (Postgres full-text)  ─┐                              │
  landlord  ────►│  2. vector search  (pgvector)            ─┴► 3. merge (RRF)              │
  keep my        │                                               4. rerank top 20 → top 5   │
  deposit?"      │  5. Claude answers using ONLY those 5 passages, citing each claim        │
                 └───────────────────────────────────────────────────────────────────────────┘
```

---

## What we use and why

| Piece | Choice | Why this one | What we didn't pick, and why |
|---|---|---|---|
| Language | **Python 3.13** | The language AI engineering job posts ask for, and it gives you Python practice. | TypeScript: you already know it, so Python adds more to your resume. |
| Law source | **NY Senate Open Legislation API** | Official, free, and returns clean JSON with section numbers, titles and effective dates. It also has an "updates since date X" endpoint, which the automation part needs. | Scraping web pages: fragile, and it's harder to tell when a law changed. |
| Splitting into chunks | **One law section = one unit**, split further only when a section is long, using LangChain's `RecursiveCharacterTextSplitter`. Each chunk starts with its citation ("General Obligations Law § 7-108 …"). | Statutes are already divided into meaningful sections. Putting the citation in every chunk means even a short subsection still "knows" which law it belongs to. That improves retrieval and makes citations exact. | Fixed 500-token windows: these split sentences mid-rule and lose which section a passage came from. |
| Embeddings | **`BAAI/bge-small-en-v1.5`**, run locally through `fastembed` | Free, fast on a laptop CPU, and no extra API key. It's a well-known open model that ranks well on retrieval benchmarks. | Paid embedding APIs: they cost money on every re-index and add another key. We can benchmark one later as an experiment. |
| Database | **Postgres + `pgvector`**, hosted on **Neon** (free tier) | One database holds the text, the vectors and the keyword index, so hybrid search is a single SQL query. It's the same database in development and production, and "Postgres" is a common requirement in job posts. Neon means you don't need Docker. | Pinecone or Chroma: a separate vector store just for embeddings, plus a second system for keyword search. |
| Search | **Hybrid: keyword (Postgres full-text) + vector, merged with Reciprocal Rank Fusion (RRF)** | Legal questions mix exact terms ("§ 7-108", "security deposit") with plain-English phrasing ("get my money back"). Keyword search catches the first kind, vector search the second, and RRF combines the two ranked lists without having to tune weights. | Vector-only search: it misses exact section numbers and defined terms. This is the classic mistake in beginner RAG projects. |
| Reranking | **Cross-encoder (local, through `fastembed`). Currently off: the eval showed it hurt (see Results log)** | Reads the question and each candidate passage *together*, which is more accurate than comparing embeddings. It's too slow to run on everything, so it runs on the top 20 only. | No reranker: lower precision. A paid rerank API: costs money, and we can compare against one later. |
| LLM | **Claude Opus 5.5** through the official `anthropic` SDK, with **search-result citations** | We pass the retrieved passages as `search_result` blocks, and Claude returns which passage supports each sentence. Citations come from the API itself, not from the model writing "[1]" in its text. A model setting turns on server-side fallback if a request is declined. | Asking the model to write citations by hand in text: it can make them up, and you can't check them reliably. |
| LangChain | **Text splitter now, LangGraph in v3 (the agent)** | In v1 we write the search pipeline ourselves so you can explain every step in an interview. ("How would you do this without LangChain?" is a common question.) LangGraph comes in when we have a real multi-step agent, where it adds real value. | Wrapping everything in LangChain from day one: hides the parts interviewers ask about. |
| Evals | **Your own question set + scripts** (v2) | Retrieval accuracy (is the right section in the top 5?) and answer accuracy (graded against the right answer). This produces the numbers for your resume bullet. | No evals: then there are no numbers to put on the resume. |
| API / UI | **FastAPI** backend + **Next.js** frontend (v2–v4) | FastAPI is the standard Python API framework. Next.js you already know from UsList, so the frontend goes quickly. | Streamlit: fast to build, but looks like a demo. |

---

## Roadmap

### v1: Security deposits, from the command line ← **we are here**
- Ingest the security-deposit sections of the General Obligations Law (§§ 7-101 to 7-109), plus Real Property Law § 235-b (habitability) and § 238-a (fee limits).
- Hybrid search, reranking, and answers from Claude with citations.
- `python -m tenant_ai.ask "..."` prints the answer, its sources, how long it took, and what it cost.

### v2: Measure it, then make it better
- Write 30, then 100, questions with known correct sections and answers. Check each one against the law; don't make answers up.
- `eval/run_retrieval.py` measures how often the right section lands in the top 5 (recall@5) and how high it ranks on average (MRR), in four setups: vector only, keyword only, hybrid, and hybrid plus reranking. **That comparison table is your resume bullet.**
- `eval/run_answers.py` uses an LLM to grade each answer against the expected one and checks that citations point to the right section.
- Add the NYC Housing Maintenance Code, the Rent Stabilization Law and Code, Good Cause Eviction (RPL Art. 6-A) and the FARE Act.
- FastAPI endpoint.

### v3: The building lookup (agent)
- Use LangGraph so the assistant can call tools: `search_law`, `lookup_building(address)` (HPD violations, registration and rent-stabilization status from NYC Open Data), and `how_to_file_complaint`.
- Example: "My heat's been off for 3 days" gets the law, plus "your building has 14 open heat violations," plus how to file a complaint.

### v4: Automation and deployment
- A scheduled job, through GitHub Actions, polls the Senate API for updates, re-indexes only the sections that changed, and logs what changed.
- Deploy: FastAPI on Render or Fly.io, Neon for the database, Next.js on Vercel. Track cost and response time for each question.

---

## Accounts you need (all free to start)

1. **NY Senate Open Legislation API key:** https://legislation.nysenate.gov (sign up on the homepage)
2. **Neon Postgres database:** https://console.neon.tech/signup. Create a project, then copy the connection string.
3. **Anthropic API key:** https://platform.claude.com/settings/keys (paid per use; one question costs a few cents on Opus)

Put them in `.env` (copy `.env.example`). Never commit `.env`.

---

## What to collect for the resume
- Retrieval accuracy before and after hybrid search and reranking (v2)
- Answer accuracy on the eval set (v2)
- Cost and response time per question (logged from v1 onward)
- Number of statute sections indexed, and how many laws and jurisdictions
- The automated law-update job (v4)

---

## Results log

### 2026-11-30: first retrieval eval (24 answerable questions, 42 chunks, 9 sections)

| Setup | hit@1 | hit@5 | MRR |
|---|---|---|---|
| Vector only | 58% | 79% | 0.67 |
| Keyword only | 50% | 92% | 0.67 |
| **Hybrid (RRF)** | **71%** | **92%** | **0.79** |
| Hybrid + MiniLM-L6 reranker | 71% | 88% | 0.78 |
| Hybrid + bge-reranker-base | 67% | 83% | 0.74 |
| Hybrid + jina-turbo reranker | 50% | 79% | 0.62 |

**What we learned**
- Hybrid beats either search method alone: +13 points hit@1 over vector, and matches keyword's hit@5.
- **Rerankers trained on web search hurt on statute text.** All three ranked worse than hybrid, so reranking is off by default.
- **Article and title breadcrumbs in chunk headers: no measurable gain yet.** § 7-109 (Attorney General enforcement) never says "deposit", so we added "Article 7: … Received As Security > Title 1 …" to each header. It didn't rescue q20, and hybrid hit@1 moved from 75% to 71% (one question out of 24, within noise). We're keeping the breadcrumbs, because they should matter once several laws with similar wording are indexed. Re-check then.
- **Still failing with hybrid search:**
  - **q20** ("Can *the state* go after a landlord…?"): the law says "attorney general", not "the state", so § 7-109 ranks 39th of 42 by meaning and 32nd by keyword. That's a vocabulary gap. Next experiment: **query rewriting**, turning the renter's question into legal terms before searching.
  - **q15** ("my building has only 4 apartments… interest-bearing account?"), rank 8: the "six or more units" rule in § 7-103(2-a) gets outranked by the longer § 7-107 and § 7-108 chunks.

### 2026-11-30: first answer eval (30 questions, graded by Claude Haiku 5.5)

| Answer model | Key facts | All facts | Cited right section | Declined out-of-scope | No unsupported claims | $/question | s/question |
|---|---|---|---|---|---|---|---|
| Claude Opus 5.5 | 82% | 75% | 92% | 100% | 77% | $0.037 | 9.6 |
| Claude Haiku 5.5 | 77% | 71% | 92% | 100% | 83% | $0.001 | 7.0 |

**What we learned**
- **Haiku is close to Opus at about 1/33 of the cost.** "All facts" differs by one question out of 24, which is within noise at this sample size. Not decided yet: re-test after the retrieval fix.
- **Both models declined all 6 out-of-scope questions.** Neither invented a broker-fee or heat rule.
- **Most wrong answers are retrieval failures, not model failures.** Claude said "the passages don't cover this" because the paragraph with the answer ranked just outside the top 5: q11 #6, q17 #6, q15 #8, q13 #14. Both models fail the same questions.
- **The retrieval eval was too generous.** It counted a hit when *any* chunk of the right section showed up, but sections 7-107 and 7-108 are split into 6 to 9 chunks. Next: label each question with the exact text that answers it, and score retrieval at the chunk level.
- **Grader caveat:** Haiku's grades haven't been spot-checked by hand yet. Some "unsupported" flags are harmless, like "NYC 311 handles heat complaints", which the system prompt itself suggests. The first grader version contradicted itself; requiring a quoted passage for each claim fixed that.

### 2026-11-30: retrieval fix: whole sections instead of chunks

**1. A stricter retrieval metric.** Each answerable question now has the exact statute phrase that answers it (37 phrases, each verified against the statute text and the chunks). `answer` = did that text reach Claude? Under this metric the old "92% hit@5" was really **79%**: the right section often appeared, but as the wrong paragraph.

**2. Parent-document retrieval.** Rank chunks with hybrid search, then send the **top 3 whole sections** those chunks come from.

| What Claude receives | Answer text reached Claude | Avg characters sent |
|---|---|---|
| Top 5 chunks (before) | 79% | 7,225 |
| Top 1 section | 67% | 7,427 |
| Top 2 sections | 83% | 16,278 |
| **Top 3 sections (production)** | **96%** | 21,916 |
| Top 4 sections | 96% | 26,025 |

Only q20 ("the state" vs "attorney general") still misses; it needs query rewriting.

**3. Determinism fix.** Keyword scores have exact ties, and Postgres returned tied rows in arbitrary order. That order changed after every re-index and flipped two questions. Both searches now break ties by chunk id, and two consecutive runs are identical.

**Answer eval after the fix (graded by Haiku 5.5)**

| Answer model | Key facts | All facts | Cited right section | Declined out-of-scope | No unsupported claims | $/question |
|---|---|---|---|---|---|---|
| Opus 5.5, chunks (before) | 82% | 75% | 92% | 100% | 77% | $0.037 |
| **Opus 5.5, sections** | **96%** | **96%** | 96% | 100% | 57%* | $0.059 |
| Haiku 5.5, chunks (before) | 77% | 71% | 92% | 100% | 83% | $0.001 |
| **Haiku 5.5, sections** | **95%** | **92%** | 96% | 100% | 70%* | $0.002 |

\* **The grader is now the weakest part of the evaluation:**
- **It misreads the statute.** § 7-108(1-a) says its rules apply to all units *except* the listed facility types, and the grader repeatedly reads it the other way around. It then flags correct answers (q04, q06, q09, q13, q15, q19).
- **It flags scope statements as legal claims.** Statements like "the passages don't cover X" get counted as unsupported legal claims.
- **It's noisy.** Re-grading the *same cached* Haiku answers gave 93%/88% the first time and 95%/92% the second, one or two questions apart.

So "no unsupported claims" is understated, and differences of one or two questions aren't meaningful yet.

**Next**
1. Fix the grader: tell it how 1-a's exception list works, exclude statements about passage scope, and spot-check 10 grades by hand. Possibly use Sonnet as the grader.
2. Add query rewriting for q20-style vocabulary gaps.
3. Choose the answer model. Haiku is within one question of Opus at about 1/30 of the cost.

### 2026-11-30: grader v2

**Changes to the grader prompt:** it now explains how to read "Except in [list]: (a)…" scope clauses and how § 7-107 and § 7-108 relate. It defines a *claim* as an affirmative statement of law, so statements like "the passages don't cover X" and hedges don't count. Inferences that follow directly from the passages count as supported.

**Consistency:** the same cached answers, graded twice by Haiku 5.5 (`python -m eval.check_grader`, $0.24):

| Verdict | Agreement between the two runs |
|---|---|
| Each expected fact present? | 105/106 = 99% |
| Declined out-of-scope? | 60/60 = 100% |
| No unsupported claims? | 54/60 = 90% |

| Answer model | Key facts | All facts | No unsupported claims |
|---|---|---|---|
| Opus 5.5 (run 1 / run 2) | 96% / 96% | **96% / 96%** | 70% / 63% |
| Haiku 5.5 (run 1 / run 2) | 89% / 88% | **83% / 79%** | 77% / 83% |

**What we learned**
- **The fixed grader exposed a real gap between the models.** Haiku's *answers* misread the same § 7-108(1-a) exception list that Haiku-as-grader used to misread. For example, on q19 it says the 14-day rule may not cover ordinary apartments. Grader v1 couldn't catch that. Opus is ahead by about 15 points on "all facts", so **Opus stays the answer model**.
- **Most remaining "unsupported" flags are real but mild.** The answers add true general knowledge that isn't in the statute: "withholding rent risks eviction", "you can sue in small claims", "your lease controls roommates". The system prompt says not to fill gaps from general knowledge, so this is a **prompt issue to fix and measure next**. A few flags are still over-strict ("mold that's making you sick is a dangerous condition").
- **Caveat:** the grader prompt was tuned on these same 30 questions, so it may be fit to them. Its real error rate comes from the human review in `eval/review/grader-check.md` (10 items).

### 2026-11-30: query rewriting + "no outside knowledge" prompt

**Query rewriting** (`tenant_ai/rewrite.py`): Haiku 5.5 rewrites the question into up to 3 statute-style searches. All of them, plus the original question, go through hybrid search and are merged with RRF. The prompt is generic and contains no mappings taken from the eval set. Rewrites are cached for repeatable evals. It costs about $0.0003 and 2 seconds per question.

| Retrieval | Answer text reached Claude | Top passage from right section |
|---|---|---|
| Top 5 chunks | 79% | 67% |
| Top 5 chunks + rewriting | **88%** | **75%** |
| Top 3 sections | 96% | 67% |
| **Top 3 sections + rewriting (production)** | **96%** | **75%** |

There were no regressions. **q20 still misses, but now for a different reason.** The rewrites do say "attorney general enforcement", and keyword search ranks § 7-109 #6–7 for them. But the small embedding model puts it 21st of 42, matching on "landlord/security deposit" over "attorney general". The many-chunk deposit sections also fill all 3 section slots. Next experiment: a larger embedding model (`bge-base-en-v1.5`, free and local).

**Prompt:** extended "don't use general knowledge" to everything said about the law: where to sue, what courts do, eviction risk, how leases or other laws apply. Practical non-legal steps are still allowed.

| Opus 5.5 (grader v2) | All facts | No unsupported claims | $/q |
|---|---|---|---|
| Before | 96% | 63–70% (two grading runs) | $0.059 |
| **After** | **96%** | **77%** | $0.060 |

The outside-knowledge additions ("withholding rent risks eviction", "sue in small claims") are gone. The +7 to 14 point gain is 2–4 questions, against 1–2 questions of grader noise, so it's likely real but small. Most remaining flags turn on whether *rent-controlled* units fall under § 7-108(1-a). The grader errs both ways on that: on q09 it calls Opus's correct reading wrong, and on u05 it misses the § 235-b(2) waiver rule. The human review will show how often.

### 2026-11-30: expanded to 42 sections of state law (v2 corpus)

**Added** (all from the NY Senate API): Real Property Law Article 6-A (Good Cause Eviction, §§ 210–218 except 213, which applies outside NYC only) and RPL §§ 223-B, 226-B, 226-C, 227, 227-A, 227-C, 227-E, 230, 232-A, 234, 235, 235-A, 235-C, 235-D, 235-E, 235-F, 235-I, 235-J, 236, 236-A. Also RPAPL §§ 711, 749, 753, 768, 853. That's 9 sections / 42 chunks → **42 sections / 147 chunks**.

**Deferred: NYC local law** (Housing Maintenance Code: heat and repairs; FARE Act: broker fees; NYC Rent Stabilization Law). It isn't in the state API, and codelibrary.amlegal.com refuses automated downloads (HTTP 403). Plan: download its bulk XML in a browser and ingest it from the file.

**Test set: 30 → 45 questions** (40 answerable, 5 out of scope). u03, u04 and u06 became answerable (q25–q27). Added q28–q40 and two new out-of-scope questions (u07 housing vouchers, u08 air conditioning). All 19 new evidence phrases were verified against the statute text.

**Retrieval (40 answerable questions, free):**

| Setup | Answer text reached Claude | Top section correct |
|---|---|---|
| Top 3 sections, no rewriting | 70% | 50% |
| **Top 3 sections + rewriting (production)** | **88%** | 65% |
| Top 4 sections + rewriting | 90% (+q27 only) | n/a |

The original 24 questions held at 96% despite 4× more competing text. Rewriting is now worth +18 points. **Kept 3 sections**: a 4th fixes one question at +27% input on every question. Re-test with a bigger set.

**Embedding model experiment (free, production setup):**

| Model | Size | Answer text reached Claude | Top section correct |
|---|---|---|---|
| **bge-small-en-v1.5 (kept)** | 67 MB | **88%** | 65% |
| bge-base-en-v1.5 | 210 MB | 82% | 78% |
| snowflake-arctic-embed-m | 430 MB | 88% | 75% |
| mxbai-embed-large-v1 | 640 MB | 80% | 68% |

Bigger models put the right section on top more often, but they don't get more answers *to Claude*, and they are 3–10× larger, which matters on a small host. q20 fails with every model, so the embedding model isn't its cause.

**Answers (Opus 5.5, graded by Haiku grader v2). Only the 29 answers whose question or retrieved text changed were generated ($1.71).** Grades are now cached too, and `--dry-run` shows the work and cost before anything is spent.

| Questions | All facts |
|---|---|
| Original 24 | 23/24 (96%), no regression |
| New 16 | 10/16 (63%) |
| **All 40** | **82%** (facts 86%, cited 88%, declined 5/5, no unsupported claims 80%) |

**Every incomplete answer is a retrieval miss, not a model error.** In 5 of them the right law never reached Claude: q20 attorney general, q27 lockouts, q28 good cause, q33 gas shut-off, q37 breaking a lease. In 2 more (q29, q35), the question needed two sections and got one. The retrieval metric counted those two as hits because it accepts any evidence phrase. **Fix the metric next:** require one phrase per needed section.

**Next**
1. Retrieval for the five misses. They're all "right section ranks 4th or lower" cases, and the hits from the big sections (227-C, 216, 7-108) crowd them out. Try ranking sections by how many top chunks they have rather than by their single best chunk, or allow a 4th section only when it scores close to the 3rd.
2. Make the evidence metric require every needed section.
3. Grader spot-check (human), still pending.

### 2026-11-30: NYC Administrative Code added (v3 corpus: 88 sections, 322 chunks)

**Source:** PDF export of the full NYC Administrative Code from amlegal, downloaded by hand: 3,655 pages, current through Local Law 2026/171 (Nov 21, 2026). The first download was the City *Charter* (bulk XML), which has no tenant law. Checked and rejected; nothing ingested. `tenant_ai/nyc_code.py` extracts the text once into `data/raw/` and splits it at `§` headings, tracking Title > Chapter > Subchapter.

**Parser checks:** read § 27-2029 (heat) and § 20-699.21 (FARE Act) in full against the PDF. Two fixes:
- **Line wrapping.** Indented lines start subdivisions; unindented lines are page-width wraps and get joined.
- **Missing sections.** Some headings sat mid-line after an editor's note, or carried a trailing period (`§ 27-2017.3.`). That merged 33 sections into their neighbors, including § 27-2017.3 (visible mold). Ingest also refuses duplicate section numbers among the kept sections.

**Indexed (45 sections):**
- Housing Maintenance Code: owner and tenant duties, access, pets, painting, mold and pests, bedbug history, water, heat, hot water, cooling (2030), locks, window guards, smoke and CO detectors
- Rent Stabilization Law §§ 26-501 to 26-517
- NYC unlawful eviction §§ 26-521 to 26-523
- FARE Act broker fees §§ 20-699.20 to 20-699.24

City citations link to the amlegal code with the section as a fragment, because the PDF has no per-section URLs.

**Long sections:** sections over 12K characters (§ 26-511 at 41K, § 27-2030, § 227-C) now send Claude the header plus the up-to-4 matching chunks, in document order and marked "[...]", instead of the whole section. This stops one section from costing ~10K tokens.

**Test set: 45 → 56 questions** (52 answerable, 4 out of scope). u01, u02, u05 and u08 became answerable as q41–q44 (broker fees, rent-stabilized increases, heat, air conditioning). Added q45–q52 (hot water, painting, pets, window guards, repairs, rent-stabilized service cuts, bedbug history, rent history). New out-of-scope questions: u09 washing machine, u10 parking, u11 rent-*controlled* increases. q24, q27 and q33 now also accept the matching city sections. All 15 new or changed evidence phrases were verified.

**Retrieval (production: top 3 sections + rewriting), free:**

| Questions | Answer text reached Claude |
|---|---|
| 40 previous answerable, state law only | 88% |
| Same 40, with city law competing | 82% before the new keys; q27 now fixed by city § 26-521 |
| **All 52** | **85%** (10 of 12 new city questions hit) |

Misses: q20, q24, q28, q29, q33, q37, q43 (pulls § 26-511 instead of § 26-510), and q52 (pulls registration § 26-516/517 instead of § 27-2005).

**Paid answer run deferred on purpose.** The dry run shows 37 new answers for about $2.29. The next step, fixing these retrieval misses, will change the passages for many of the same questions, so running now would mean paying twice.

### 2026-11-30: retrieval fix: pack sections by a character budget

**Diagnosis** (`eval` misses at 85%): 5 of the 8 misses were near misses, with the right section ranked 4th–8th (q20, q24, q29, q37, q43). The 3 slots were taken by long multi-chunk sections (§ 227-C, § 216, § 7-108, § 26-511 at 10–13K characters each). The other 3 were deep misses: q28 (§ 215 at #31), q33 (§ 768 at #12), q52 (§ 27-2005 at #28).

**Experiment** (`python -m eval.experiment_packing`, free apart from ~2¢ of new rewrites):

| Setup | Answer text reached Claude | Avg characters sent | Sections |
|---|---|---|---|
| Current: top 3 whole sections (long >12K trimmed) | 85% | 17,851 | 3.0 |
| **Budget 20K, trim sections >6K, up to 6** | **92%** | 18,810 | 5.7 |
| Budget 20K, trim >8K, up to 6 | 87% | 18,845 | 5.0 |
| Budget 24K, trim >6K, up to 6 | 92% | 21,217 | 6.0 |
| Rewrite prompt v2 ("name the governing law"), 3 sections | 79% | 17,991 | 3.0 |
| v2 + budget 20K | 88% | 18,758 | 5.6 |

- **Adopted: budget 20K, trim >6K, up to 6 sections.** +7 points for +5% characters (about the same cost), and no question got worse.
- **Rejected: rewrite v2.** Asking Haiku to name the governing law made retrieval *worse*.

**Answer-key corrections** (not retrieval changes, and reported separately). § 216 also states the good-cause requirement for non-renewal (q28). § 26-517(b) makes rent registration information available to the tenant (q52). Both phrases were verified and added as alternatives. With them, production coverage is **94% (49/52)**. Without them it's 92%.

Still missing: q28, q33, q37, all deep misses. Not tuned further, to avoid fitting the retriever to individual questions.

**Cost control:** the change altered the passages for all 56 questions (dry run: 56 new answers, $3.47). Added `--batch`, which generates answers through the Message Batches API at half price, can resume after an interruption, and runs without server-side fallbacks. The dry run with `--batch` came to $1.79.

**Answers after the fix** (Opus 5.5 via Batch API, Haiku grader v2; 56 questions, $1.69 answers + $0.11 grading):

| Questions | All facts |
|---|---|
| Original q01–q24 | 23/24 |
| State law q25–q40 | 11/16 |
| City law q41–q52 | 11/12 |
| **All 52 answerable** | **87%** (facts 90%, cited 94%, declined 4/4, no unsupported claims 88%) |

Comparable to the previous run: the 40 questions from before went from 33/40 to 34/40, and "no unsupported claims" went from 80% to 88%.

**Attribution of the 7 incomplete answers:**
- **Retrieval misses (3):** q28, q33, q37. The right law never reached Claude.
- **Caused by the new trimming (2):** q03 needs § 7-108's seasonal-rental subdivisions, and q44 needs § 27-2030's 78°F definition. Both were in parts that trimming cut. **q03 is a regression** (it was correct with whole sections).
- **Multi-section questions (2):** q29 also needs § 211 (local rent standard), and q35 also needs § 235-E. The retrieval metric accepts *any* evidence phrase, so it scored these as hits.

**Next (free to measure first):**
1. Make the retrieval metric require evidence for *each* needed section. That catches q29 and q35 types.
2. Smarter trimming: keep chunks that are definitions or numbered conditions, or raise the trim threshold for sections like § 7-108, so q03 and q44 recover without giving back the packing gain.
3. Then one batched Opus run, only for the questions whose passages change.

### 2026-11-30: strict retrieval metric + section-local trimming

**Strict metric.** `evidence_groups` (37 verified phrases on 26 questions) lists text that must *also* reach Claude when a question's facts sit in different sections, or in different parts of a long, trimmable section. `complete` = the main evidence **and** every group arrived. On the previous production setup it scored **87%, the same as the Opus answer eval, with the same 7 misses**. So the free retrieval metric now predicts answer completeness, and retrieval changes can be judged before paying for answers.

**Trimming experiment** (`python -m eval.experiment_trimming`, free):

| Variant (rewriting + packing) | Complete | Avg characters |
|---|---|---|
| Current: 4 ranked parts, budget 20K | 87% | 18,810 |
| 6 ranked parts | 85% | 19,092 |
| 4 ranked + 2 local | 88% | 19,006 |
| 4 ranked + 3 local | 88% | 18,943 |
| 3 ranked + 3 local | 87% | 18,874 |
| Trim >8K, 4 ranked + 2 local | 87% | 18,873 |
| **Budget 24K, 4 ranked + 2 local (adopted)** | **90%** | 21,801 |
| Trim >12K (keep § 7-108 whole), budget 24K | 83% | 22,453 |

"Local" = a vector search restricted to the section being trimmed, for the question and each rewrite. The global ranking keeps only each search's top 20 chunks, so a long section's relevant paragraph can be missing from it entirely. Adopted: fixes q03 (the trimming regression), q35, q37 and q43, for about 16% more input (~0.3¢ per live question on Opus).

**Caveat:** the best of 8 variants was chosen on the same 52 questions, and the gaps between variants are 1–3 questions. Some of the gain may be fit to this set. Re-check once the test set grows.

Still incomplete: q28, q29 (§ 211 not retrieved), q33, q37 (lenient hit, strict miss) and q44 (§ 27-2030's 78°F definition and opt-in date).

**Answers with this setup** (Opus 5.5, Batch API, 53 changed answers; $1.72 answers + $0.11 grading):

| | Previous run | **Now** |
|---|---|---|
| All facts (52 answerable) | 87% | **90% (47/52)** |
| Key facts | 90% | 92% |
| Cited a right section | 94% | 94% |
| Declined out-of-scope | 4/4 | 4/4 |
| No unsupported claims | 88% | **93%** |
| Cost per question (live, non-batch) | ~6¢ | ~6.5¢ |

**The strict retrieval metric matched answer completeness on 52/52 questions.** Every incomplete answer (q28, q29, q33, q37, q44) is one where retrieval didn't deliver all the needed text, and every question that got all its text was answered completely. So the remaining gap is entirely retrieval, and future retrieval changes can be screened for free.

**Progress on this test set:** chunks only 75% → whole sections 96% (24 questions) → expanded corpus 82% (40) → +city law 87% (52) → **90% (52)**.

### 2026-11-30: grader spot-check (model-assisted)

Claude Opus 5.5 checked all 88 verdicts on the 10-item review sheet against the statute text (`eval/review/grader-check.md`). **This is a second-model audit, not a human review.** A human pass is still pending.

| Verdict type | Grader correct |
|---|---|
| Fact present or missing (drives "all facts") | 16/16 |
| Declined out-of-scope | 3/3 |
| Claim supported or not (drives "no unsupported claims") | 66/69 |

Errors: 2 too strict (a direct inference from § 235-b; a statement about passage scope) and 1 too lenient ("new owner responsible only if transferred", which § 7-108(2) contradicts). **Conclusion:** the "all facts" metric is reliable on this sample. "No unsupported claims" carries a few points of error in each direction.

### 2026-11-30: sources review → public version uses state law only

Checked the reuse terms of every source:

| Source | Terms | Decision |
|---|---|---|
| NY Senate Open Legislation API / nysenate.gov | Site text is CC BY-NC-ND 3.0 plus a "CC+" waiver (derivatives and commercial use allowed except for political fundraising). The API docs state no restrictions. | **Use** |
| American Legal Publishing (ICC Terms of Use) | Personal, internal or non-commercial use of the site only. No reproducing or displaying on third-party websites, no derivative use, no data-mining or extraction tools. | **Don't republish without permission** |
| nyc.gov (DOB Housing Maintenance Code PDF, Apr 2026, current) | All content "the property of the City of New York. All rights are reserved"; permission requests go to the agency | Possible after permission |
| nycadmincode.readthedocs.io | CC0, but **outdated**: it still has the pre-2017 heat rule (55°F at night when below 40°F outside) | **Reject**, as it would give wrong answers |

Statute text itself isn't copyrightable (*Georgia v. Public.Resource.Org*, 2020), but the publishers' terms of use are contracts covering use of their sites. **Decision:** the public version indexes state law only (`INCLUDE_CITY_LAW=false`, default). City law isn't ingested or stored in the production database. Next step: ask the NYC Law Department or ICC for permission.

**State-only retrieval** (40 questions; the 12 city-only questions are skipped by `eval/questions.py`): strict `complete` **90% (36/40)**, `answer` 92%. Misses: q28, q29, q33, q37 (known deep misses). No paid answer run: answers on these 40 questions were measured at 36/40 complete in the previous run, and the strict retrieval metric (which matched answers 52/52) predicts the same here.

### 2026-11-30: security review and abuse protections

**Threats researched:** OWASP LLM10 *Unbounded Consumption* ("denial of wallet"), "inference theft" (using a public chatbot as a free model), X-Forwarded-For spoofing to bypass per-IP rate limits (e.g. CVE-2025-59152), IP-rotating bots, output-length amplification, and leaked keys (LLMjacking).

**Audit findings → fixes:**

| Finding | Fix | Verified |
|---|---|---|
| Rate limit keyed on the *leftmost* X-Forwarded-For entry, which the client controls, so a forged header gave unlimited requests | `client_ip()` trusts only the entry added by the configured number of proxies (`TRUSTED_PROXY_HOPS`) | Unit test: forged leftmost IPs still hit the limit. **After deploying, confirm Render's header behavior with a forged-header request.** |
| Daily budget kept in memory, so it reset on every restart (Render free tier sleeps when idle) | `DbSpendGuard`: `spend_daily` table, atomic `INSERT … ON CONFLICT … WHERE spent + x <= budget` | Live on Neon: 10 concurrent reserves of $0.09 against $0.30 → exactly 3 allowed; a new guard instance still sees the spend |
| `max_tokens` 16,000 (~$0.37 worst case per question) | 3,000 (the longest of 228 real answers was 2,103 output tokens, including thinking); truncated answers are flagged and not cached | — |
| Off-topic requests cost ~5¢ each (Opus did refuse a coding request) | Haiku topic check in parallel with rewriting; declines before Opus. The rewrite prompt is unchanged, so eval caches stay valid. | 61/61 tenant questions allowed (56 eval + 5 vague or misspelled), 7/7 off-topic or jailbreak prompts declined |
| No bot protection | Cloudflare Turnstile: widget on the page, token verified server-side, single-use, reset after each question; fails closed | Browser test with Cloudflare test keys; always-fail secret → 403; missing token → 403 |
| No global cap, no size or concurrency limits | 60/hour global, 4 KB body (413), 4 concurrent answers (503) | Tests and live 413 |
| Repeated questions paid again | In-memory answer cache, keyed by a SHA-256 of the normalized question (the text isn't stored), 24h, 500 entries | Live: repeat → $0.00, 385 ms |
| `/health` exposed spend; FastAPI docs public | Removed | Test |
| Errors after a model call were settled at $0 | Errors settle at the reserved worst case | Test |

**Still for the owner (before launch):** set a monthly spend limit on the Anthropic account; create a production-only API key; rotate the Neon password and Anthropic key that were shared in chat; create Cloudflare Turnstile keys. The terms page now describes the cache and Turnstile.

### 2026-11-30: independent reviews, fixes, and the measured public version

Four independent reviews ran in parallel: hiring manager, senior engineer, RAG evaluation, and security. Code and security fixes are in commit "Fix review findings". The most important was a **spend-cap bypass**: a client disconnecting mid-answer refunded the whole reservation. After the fix, a live test of a dropped request recorded $0.12, not $0.

**Evaluation reviewer's main points, and what changed:**
- The headline mixed city-law questions into a state-only product, and "75% → 90%" compared different test sets, corpora and grader versions. → The README now reports the **measured public version** with Wilson intervals, plus one like-for-like series.
- "Retrieval matched answers 52/52" was partly by construction, because the evidence groups were added after the misses were seen. → Re-tested with labels fixed *before* the run (below).
- Everything was tuned on the same questions. → Held-out protocol added (`eval/holdout/README.md`); it needs outside questions.

**Public version, measured** (state law only, current system prompt; Opus 5.5 via Batch API, $1.42 answers + $0.09 grading):

| | Count | 95% Wilson |
|---|---|---|
| All key facts (answerable) | 36/40 = 90% | 77–96% |
| Original 24 questions | 24/24 | 86–100% |
| Declined out-of-scope | 4/4 | 51–100% |
| No unsupported claims (all 44) | 39/44 = 89% | 76–95% |

The strict retrieval metric agreed with answer completeness on **40/40**, with labels fixed before this run. Misses: q28, q29, q33, q37, all retrieval. The remaining unsupported-claim flags are mostly inferences: "a mold complaint to the city fits this", or "two separate written notices are required" for q35, which is arguably correct.

### 2026-12-01: deployment, request log and alerts

**Deployed:** frontend on Vercel (`nyc-tenant-ai.vercel.app`), API on Render (free plan, from `render.yaml`), database on Neon. Checked live: `/health` 200 in production mode; `/ask` with no bot token → 403 at $0; CORS preflight from another origin refused, from the Vercel origin allowed; the real site key and API address are built into the page; one real question answered end to end.

**Spend ceilings, from the outside in:** Anthropic account with auto-reload off (the card is never charged automatically) and a $20/month org limit; the production key in its own workspace capped at $6/month; the app's daily cap lowered from $2.00 to **$0.50** so one bad day can't use a third of the month.

**Added:** `ask_log` (per request: outcome, Opus tokens, cost, seconds, and a daily HMAC visitor code that can't be reversed to the IP; never the question; kept 30 days) and phone alerts. Verified live: 12 budget-refused requests recorded at $0 from 3 visitor codes, the same code across restarts once `IP_HASH_SECRET` was set.

**What broke, and the fixes:**

| Problem | Cause | Fix |
|---|---|---|
| A 503 for the first visitor after a quiet spell | Neon closes idle connections and suspends its compute; the pool handed out a dead connection | Pool checks each connection before use (`check=ConnectionPool.check_connection`) |
| Phone alerts never arrived; silent at first | ntfy.sh answered HTTP 429 "daily message quota reached". Its free limits are per IP, **even with an account token**, and Render's free plan shares outgoing IPs, so other apps had used the quota. The code also ignored non-2xx replies. | Log the status of failed alerts; moved to a Discord webhook (mentions disabled) |
| Testing locked the site for the day | Testing had spent $0.39 of the new $0.50 cap, and each question reserves $0.12 up front | Expected behavior. It also made a free test of the "budget used up" path and alert. |

**Still to verify live:** the per-visitor limit (11th question → 429) and a forged `X-Forwarded-For` (`TRUSTED_PROXY_HOPS=1`).
