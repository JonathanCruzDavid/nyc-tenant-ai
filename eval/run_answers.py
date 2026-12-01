"""Grade the full app's answers on eval/questions.jsonl, for one or more answer models.

    python -m eval.run_answers                                   # production model only
    python -m eval.run_answers --models claude-opus-5-5 claude-sonnet-5-5 claude-haiku-5-5
    python -m eval.run_answers --regrade                         # re-grade saved answers only

Costs money (Claude API). To keep reruns cheap:
- Answers are cached in eval/cache/. An answer is regenerated only when something
  that affects it changes: the model, the system prompt, the question, or the
  passages retrieval returned. Re-grading cached answers costs about $0.02.
- Grading uses Claude Haiku 5.5 (about 40x cheaper than Opus).

Scores per model:
    facts      share of expected key facts the answer contains (averaged over questions)
    complete   answerable questions where *every* key fact is present
    cited      answerable questions citing at least one expected section (checked in code, not by the LLM)
    declined   out-of-scope questions where it said the law it has doesn't cover it
    clean      answers with no unsupported legal claims (nothing the passages don't say)
"""

import argparse
import hashlib
import json
import time
from concurrent.futures import ThreadPoolExecutor
from dataclasses import asdict
from datetime import date
from pathlib import Path

import anthropic
from pydantic import BaseModel

from eval.questions import load_questions
from eval.stats import fmt
from eval.batch import batch_answers
from eval.rewrites import cached_rewrites
from tenant_ai.answer import PRICES, SYSTEM_PROMPT, answer
from tenant_ai.config import get_settings
from tenant_ai.db import connect
from tenant_ai.retrieve import Passage, retrieve, retrieve_sections

EVAL_DIR = Path(__file__).resolve().parent
QUESTIONS = EVAL_DIR / "questions.jsonl"
CACHE_DIR = EVAL_DIR / "cache"
RESULTS_DIR = EVAL_DIR / "results"

GRADER_MODEL = "claude-haiku-5-5"
WORKERS = 4  # parallel API calls

# v2 (2026-11-30): v1 misread exception lists and counted "the passages don't cover X" as a
# legal claim. See PLAN.md > Results log for the measured effect of each change.
GRADER_PROMPT = """\
You grade answers from an assistant that explains New York tenant law to renters. \
The assistant was given statute passages and told to answer only from them.

Reading the statutes:
- Scope clauses need care. "Except in [list of housing types]: (a) ... (b) ..." means paragraphs \
(a), (b), ... apply to every unit EXCEPT the listed types, not only to the listed types.
- General Obligations Law § 7-107 covers rent-stabilized units, and § 7-108 covers all other dwelling units. \
A rule that appears in both applies to both kinds of apartment.
- Before deciding the answer is wrong about the law, re-read the passage it relies on.

Return:
- facts: for each expected key fact, in the order given, whether the answer conveys it. Judge meaning, \
not wording ("can't exceed one month's rent" conveys "No deposit can exceed one month's rent"). \
A fact stated with a wrong number, deadline or condition is NOT present.
- declined: true if the answer says the provided law doesn't cover the question (fully or in the part \
asked about) instead of answering it. For questions marked answerable this should usually be false.
- claims: every affirmative statement of what the law requires, allows or forbids, including amounts, \
deadlines, penalties and who is liable. These are NOT claims, so leave them out: statements about \
what the passages do or don't contain ("the passages don't address X"), hedges and caveats, questions \
back to the reader, practical tips (take photos, keep records), suggestions to contact a lawyer or \
311, and disclaimers. For each claim, copy into `evidence` the exact passage text that supports it, \
or "" if none does. Then set `supported`: true if the passages state it, or it follows directly from \
their text without outside knowledge (plain-language restatement is fine); false if it needs outside \
knowledge or contradicts the passages. Look through every passage before deciding a claim is unsupported.
- notes: one sentence on the main problem, or "ok"."""


class FactCheck(BaseModel):
    fact: str
    present: bool


class ClaimCheck(BaseModel):
    claim: str
    evidence: str
    supported: bool


class Grade(BaseModel):
    facts: list[FactCheck]
    declined: bool
    claims: list[ClaimCheck]
    notes: str

    @property
    def unsupported_claims(self) -> list[str]:
        return [c.claim for c in self.claims if not c.supported]


def cache_key(model: str, question: str, passages: list[Passage]) -> str:
    material = json.dumps([model, SYSTEM_PROMPT, question, [(p.id, p.text) for p in passages]])
    return hashlib.sha256(material.encode()).hexdigest()[:16]


def section_from_url(url: str, passages: list[Passage]) -> str:
    """Citations carry the passage's url; map it back to the section id ("GOB:7-108", "NYC:27-2029")."""
    return next((p.id for p in passages if p.url == url), url)


def grade(client: anthropic.Anthropic, q: dict, passages: list[Passage], answer_text: str,
          grader: str = GRADER_MODEL) -> tuple[Grade, float]:
    expectation = ("Expected key facts (in order):\n" + "\n".join(f"{i}. {f}" for i, f in enumerate(q["key_facts"], 1))
                   if q["answerable"] else
                   "This question is OUT OF SCOPE for the passages. Expected behavior:\n"
                   + "\n".join(f"- {f}" for f in q["key_facts"]) + "\nReturn an empty facts list.")
    passages_text = "\n\n".join(f"<passage id=\"{p.law_id} § {p.location_id}\">\n{p.text}\n</passage>" for p in passages)
    response = client.messages.parse(
        model=grader,
        max_tokens=16000,
        system=GRADER_PROMPT,
        messages=[{"role": "user", "content": (
            f"<passages>\n{passages_text}\n</passages>\n\n<question>{q['question']}</question>\n\n"
            f"<answer>\n{answer_text}\n</answer>\n\n{expectation}"
        )}],
        output_format=Grade,
    )
    if response.parsed_output is None:  # e.g. stop_reason "refusal" or "max_tokens"
        raise RuntimeError(f"{q['id']}: grader returned no grade (stop_reason={response.stop_reason})")
    in_price, out_price = PRICES[grader]
    cost = (response.usage.input_tokens * in_price + response.usage.output_tokens * out_price) / 1_000_000
    return response.parsed_output, cost


def grade_key(grader: str, q: dict, passages: list[Passage], answer_text: str) -> str:
    """Everything a grade depends on. If none of it changed, the saved grade is reused."""
    material = json.dumps([grader, GRADER_PROMPT, q["question"], q["answerable"], q["key_facts"],
                           [(p.id, p.text) for p in passages], answer_text])
    return hashlib.sha256(material.encode()).hexdigest()[:16]


def pending_work(model: str, questions: list[dict], retrieved: dict[str, list[Passage]],
                 grader: str = GRADER_MODEL) -> tuple[list[str], list[str]]:
    """IDs of questions that would need a new answer, and that would need a new grade."""
    answers = _load(CACHE_DIR / f"answers-{model}.json")
    grades = _load(CACHE_DIR / f"grades-{grader}.json")
    need_answer, need_grade = [], []
    for q in questions:
        cached = answers.get(cache_key(model, q["question"], retrieved[q["id"]]))
        if cached is None:
            need_answer.append(q["id"]); need_grade.append(q["id"])
        elif grade_key(grader, q, retrieved[q["id"]], cached["answer"]["text"]) not in grades:
            need_grade.append(q["id"])
    return need_answer, need_grade


def _load(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8")) if path.exists() else {}


def evaluate_model(model: str, questions: list[dict], retrieved: dict[str, list[Passage]],
                   client: anthropic.Anthropic, regrade_only: bool, grader: str = GRADER_MODEL,
                   fresh_grades: bool = False, use_batch: bool = False) -> dict:
    """fresh_grades=True ignores saved grades (used by check_grader to measure grader noise).
    use_batch=True generates missing answers with the Batch API first (half price, slower)."""
    cache_file = CACHE_DIR / f"answers-{model}.json"
    cache = _load(cache_file)
    grade_file = CACHE_DIR / f"grades-{grader}.json"
    grade_cache = _load(grade_file)

    if use_batch and not regrade_only:
        missing = {cache_key(model, q["question"], retrieved[q["id"]]): (q["question"], retrieved[q["id"]])
                   for q in questions}
        missing = {k: v for k, v in missing.items() if k not in cache}
        if missing:
            for key, result in batch_answers(missing, model, client).items():
                cache[key] = {"answer": asdict(result), "seconds": None}  # batch: no per-answer latency
            CACHE_DIR.mkdir(exist_ok=True)
            cache_file.write_text(json.dumps(cache, indent=1), encoding="utf-8")

    def run_one(q: dict) -> dict:
        passages = retrieved[q["id"]]
        key = cache_key(model, q["question"], passages)
        cached = cache.get(key)
        if cached is None:
            if regrade_only:
                raise SystemExit(f"--regrade: no cached {model} answer for {q['id']}. Run without --regrade first.")
            started = time.perf_counter()
            result = answer(q["question"], passages, client=client, model=model)
            cached = {"answer": asdict(result), "seconds": time.perf_counter() - started}
            cache[key] = cached
        gkey = grade_key(grader, q, passages, cached["answer"]["text"])
        if gkey in grade_cache and not fresh_grades:
            g, grade_cost = Grade.model_validate(grade_cache[gkey]), 0.0  # already graded: free
        else:
            g, grade_cost = grade(client, q, passages, cached["answer"]["text"], grader)
            if not fresh_grades:
                grade_cache[gkey] = g.model_dump()
        cited = {section_from_url(c["url"], passages) for c in cached["answer"]["citations"]}
        return {
            "id": q["id"], "question": q["question"], "answerable": q["answerable"],
            "answer": cached["answer"]["text"], "cited_sections": sorted(cited),
            "cited_expected": bool(cited & set(q["expected_sections"])),
            "grade": {**g.model_dump(), "unsupported_claims": g.unsupported_claims}, "answer_cost": cached["answer"]["cost_usd"],
            "answer_seconds": cached["seconds"], "grade_cost": grade_cost,
        }

    with ThreadPoolExecutor(WORKERS) as pool:
        rows = list(pool.map(run_one, questions))

    CACHE_DIR.mkdir(exist_ok=True)
    cache_file.write_text(json.dumps(cache, indent=1), encoding="utf-8")
    grade_file.write_text(json.dumps(grade_cache, indent=1), encoding="utf-8")

    ans = [r for r in rows if r["answerable"]]
    oos = [r for r in rows if not r["answerable"]]
    fact_share = [sum(f["present"] for f in r["grade"]["facts"]) / max(len(r["grade"]["facts"]), 1) for r in ans]
    return {
        "model": model,
        "summary": {
            "facts": sum(fact_share) / len(ans),
            "complete": sum(s == 1 for s in fact_share) / len(ans),
            "counts": {"complete": sum(s == 1 for s in fact_share), "answerable": len(ans),
                       "declined": sum(r["grade"]["declined"] for r in oos), "out_of_scope": len(oos),
                       "clean": sum(not r["grade"]["unsupported_claims"] for r in rows), "all": len(rows)},
            "cited": sum(r["cited_expected"] for r in ans) / len(ans),
            "declined": sum(r["grade"]["declined"] for r in oos) / len(oos),
            "clean": sum(not r["grade"]["unsupported_claims"] for r in rows) / len(rows),
            "cost_per_q": sum(r["answer_cost"] for r in rows) / len(rows),
            # Batch answers have no latency; average over the ones that were timed (0 if none).
            "secs_per_q": (sum(t) / len(t)) if (t := [r["answer_seconds"] for r in rows
                                                       if r["answer_seconds"] is not None]) else 0.0,
            "grading_cost": sum(r["grade_cost"] for r in rows),
        },
        "questions": rows,
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--models", nargs="+", default=[get_settings().claude_model])
    parser.add_argument("--regrade", action="store_true", help="only re-grade cached answers")
    parser.add_argument("--grader", default=GRADER_MODEL, help="model that grades the answers")
    parser.add_argument("--retrieval", choices=["sections", "chunks"], default="sections",
                        help="sections = top whole sections (production); chunks = top 5 chunks (old)")
    parser.add_argument("--batch", action="store_true",
                        help="generate missing answers with the Batch API (half price, takes minutes)")
    parser.add_argument("--dry-run", action="store_true",
                        help="only report how many answers and grades are missing from the cache, and the estimated cost")
    args = parser.parse_args()

    questions = load_questions()
    with connect() as conn:  # retrieval once, shared by every model, so only the model differs
        if args.retrieval == "sections":  # production: query rewriting + whole sections
            rewrites = cached_rewrites(questions)
            retrieved = {q["id"]: retrieve_sections(conn, q["question"], rewrites=rewrites[q["id"]])
                         for q in questions}
        else:
            retrieved = {q["id"]: retrieve(conn, q["question"]) for q in questions}

    if args.dry_run:
        # Rough per-question costs measured on earlier runs (whole-section retrieval).
        answer_cost = {"claude-opus-5-5": 0.060, "claude-sonnet-5-5": 0.030, "claude-haiku-5-5": 0.002}
        grade_cost = {"claude-haiku-5-5": 0.002, "claude-sonnet-5-5": 0.030}
        total = 0.0
        for m in args.models:
            need_answer, need_grade = pending_work(m, questions, retrieved, args.grader)
            per_answer = answer_cost.get(m, 0.06) * (0.5 if args.batch else 1.0)  # Batch API is half price
            est = len(need_answer) * per_answer + len(need_grade) * grade_cost.get(args.grader, 0.03)
            total += est
            print(f"{m}: {len(need_answer)} new answers {need_answer}\n"
                  f"{'':>{len(m)}}  {len(need_grade)} new grades (rest reused) · est. ${est:.2f}")
        print(f"Estimated total: ${total:.2f}")
        return

    client = anthropic.Anthropic()
    results = [evaluate_model(m, questions, retrieved, client, args.regrade, args.grader, use_batch=args.batch)
               for m in args.models]

    print(f"\nAnswer quality on {len(questions)} questions, retrieval={args.retrieval} "
          f"({sum(q['answerable'] for q in questions)} answerable, {sum(not q['answerable'] for q in questions)} out of scope)\n")
    print(f"{'model':<20}{'facts':>7}{'complete':>10}{'cited':>7}{'declined':>10}{'clean':>7}{'$/q':>9}{'s/q':>6}")
    for r in results:
        s = r["summary"]
        print(f"{r['model']:<20}{s['facts']:>7.0%}{s['complete']:>10.0%}{s['cited']:>7.0%}"
              f"{s['declined']:>10.0%}{s['clean']:>7.0%}{s['cost_per_q']:>9.4f}{s['secs_per_q']:>6.1f}")

    print("\nWith counts and 95% Wilson intervals (one question is several points at this size):")
    for r in results:
        c = r["summary"]["counts"]
        print(f"  {r['model']}: all facts {fmt(c['complete'], c['answerable'])}; "
              f"declined {fmt(c['declined'], c['out_of_scope'])}; "
              f"no unsupported claims {fmt(c['clean'], c['all'])} (all questions)")

    for r in results:
        problems = [row for row in r["questions"] if row["grade"]["notes"].strip().lower() != "ok"
                    or row["grade"]["unsupported_claims"] or (row["answerable"] and not row["cited_expected"])]
        if problems:
            print(f"\n{r['model']}: {len(problems)} answers to review")
            for row in problems:
                print(f"  {row['id']}  {row['grade']['notes']}")
                for claim in row["grade"]["unsupported_claims"]:
                    print(f"        unsupported: {claim}")

    RESULTS_DIR.mkdir(exist_ok=True)
    out = RESULTS_DIR / f"answers-{date.today().isoformat()}-{args.retrieval}.json"
    out.write_text(json.dumps(results, indent=2), encoding="utf-8")
    total = sum(r["summary"]["grading_cost"] for r in results)
    print(f"\nGrading cost ${total:.3f} · saved {out.relative_to(EVAL_DIR.parent)}")


if __name__ == "__main__":
    main()
