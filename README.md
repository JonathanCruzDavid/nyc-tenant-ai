# NYC Tenant AI

Ask questions about your rights as a New York City renter and get answers from the actual text of New York law, with a citation for every claim.

> Legal information, not legal advice.

**Status:** v2. Covers NY security deposits, fees, habitability, Good Cause Eviction, lease renewal and non-renewal notices, roommates, subletting, retaliation, lockouts and more: 42 statute sections. NYC local law (heat, broker fees) is not indexed yet. See [PLAN.md](PLAN.md) for the architecture, the measured results and the roadmap.

## How it works
1. **Ingest:** pulls statute sections from the NY Senate Open Legislation API and splits them into chunks that each carry their own citation.
2. **Index:** embeds the chunks with a local model (`bge-small-en-v1.5`) and stores them in Postgres with pgvector plus a full-text index.
3. **Rewrite:** a small model (Claude Haiku) turns the renter's question into a few searches phrased the way a statute would put it.
4. **Retrieve:** runs keyword and vector search for the question and each rewrite, merges the results with Reciprocal Rank Fusion, and sends the top 3 *whole sections* those chunks belong to. (A cross-encoder reranker was tested and is off because it hurt accuracy.)
5. **Answer:** Claude Opus answers using only those sections, and the citations come back through the API.
6. **Evaluate:** `eval/` holds 45 questions with verified answers, scripts that score retrieval and answers, and a log of every experiment in PLAN.md.

## Setup (Windows PowerShell)
```powershell
py -3.13 -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
copy .env.example .env   # then fill in the three keys
```

## Run
```powershell
python -m tenant_ai.ingest     # download statutes -> data/chunks.jsonl
python -m tenant_ai.index      # embed + load into Postgres
python -m tenant_ai.ask "Can my landlord keep my deposit for normal wear and tear?" --show-passages
pytest                         # offline tests
```
