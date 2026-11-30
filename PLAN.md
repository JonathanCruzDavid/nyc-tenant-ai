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
| Reranking | **Cross-encoder `ms-marco-MiniLM-L-6-v2`** (local, through `fastembed`) | Reads the question and each candidate passage *together*, which is more accurate than comparing embeddings. It's too slow to run on everything, so it runs on the top 20 only. | No reranker: lower precision. A paid rerank API: costs money, and we can compare against one later. |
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
