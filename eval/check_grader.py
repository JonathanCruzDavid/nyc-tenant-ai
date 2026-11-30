"""Check whether the grader can be trusted. Grades only cached answers, so the cost is grading only.

    python -m eval.check_grader                         # Haiku grader, 2 runs
    python -m eval.check_grader --grader claude-sonnet-5-5

1. Consistency: grade the same answers twice and report how often the two runs agree
   on each verdict. A grader that disagrees with itself can't separate real changes from noise.
2. Human review: writes eval/review/grader-check.md, 10 graded answers for a person to
   mark agree/disagree. Grader verdicts that disagree with a careful human are the real error rate.
"""

import argparse
import json
import random
from pathlib import Path

import anthropic

from eval.rewrites import cached_rewrites
from eval.run_answers import GRADER_MODEL, QUESTIONS, evaluate_model
from tenant_ai.db import connect
from tenant_ai.retrieve import retrieve_sections

ANSWER_MODELS = ["claude-opus-5-5", "claude-haiku-5-5"]
REVIEW_FILE = Path(__file__).resolve().parent / "review" / "grader-check.md"
REVIEW_SIZE = 10


def verdicts(row: dict) -> dict:
    g = row["grade"]
    return {
        "facts": [f["present"] for f in g["facts"]],
        "declined": g["declined"],
        "clean": not g["unsupported_claims"],
    }


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--grader", default=GRADER_MODEL)
    args = parser.parse_args()

    questions = [json.loads(l) for l in QUESTIONS.read_text(encoding="utf-8").splitlines() if l.strip()]
    with connect() as conn:
        rewrites = cached_rewrites(questions)
        retrieved = {q["id"]: retrieve_sections(conn, q["question"], rewrites=rewrites[q["id"]])
                     for q in questions}
    client = anthropic.Anthropic()

    runs = [[evaluate_model(m, questions, retrieved, client, True, args.grader, fresh_grades=True)
             for m in ANSWER_MODELS]
            for _ in range(2)]

    print(f"\nGrader {args.grader}, same cached answers graded twice\n")
    print(f"{'answer model':<20}{'run':>4}{'facts':>7}{'complete':>10}{'declined':>10}{'clean':>7}")
    for i, run in enumerate(runs, 1):
        for r in run:
            s = r["summary"]
            print(f"{r['model']:<20}{i:>4}{s['facts']:>7.0%}{s['complete']:>10.0%}{s['declined']:>10.0%}{s['clean']:>7.0%}")

    agree = {"fact": [0, 0], "declined": [0, 0], "clean": [0, 0]}
    unstable = []
    for a_run, b_run in zip(*runs):
        for a, b in zip(a_run["questions"], b_run["questions"]):
            va, vb = verdicts(a), verdicts(b)
            for x, y in zip(va["facts"], vb["facts"]):
                agree["fact"][0] += x == y; agree["fact"][1] += 1
            for k in ("declined", "clean"):
                agree[k][0] += va[k] == vb[k]; agree[k][1] += 1
            if va != vb:
                unstable.append(f"{a_run['model']} {a['id']}")
    print("\nSelf-agreement between the two runs:")
    for k, (same, total) in agree.items():
        print(f"  {k:<9} {same}/{total} = {same / total:.0%}")
    if unstable:
        print(f"  verdicts changed on: {', '.join(unstable)}")
    cost = sum(r["summary"]["grading_cost"] for run in runs for r in run)
    print(f"\nGrading cost ${cost:.3f}")

    # Review sheet: unstable or flagged answers first (where grader errors hide), then a random fill.
    rows = [(r["model"], row) for r in runs[0] for row in r["questions"]]
    flagged = [x for x in rows if f"{x[0]} {x[1]['id']}" in unstable or not verdicts(x[1])["clean"]
               or (x[1]["answerable"] and not all(verdicts(x[1])["facts"]))]
    rest = [x for x in rows if x not in flagged]
    random.Random(7).shuffle(flagged); random.Random(7).shuffle(rest)
    picked = (flagged[:7] + rest)[:REVIEW_SIZE]
    by_id = {q["id"]: q for q in questions}

    lines = [f"# Grader spot-check ({args.grader})", "",
             "For each item, read the answer and the grader's verdicts, then fill in **Your verdict**.",
             "Judge the grader, not the answer: is each ✅/❌ right? Use the statute links if unsure.", ""]
    for n, (model, row) in enumerate(picked, 1):
        q, g = by_id[row["id"]], row["grade"]
        lines += [f"---", f"## {n}. {row['id']} · answered by {model}", f"**Question:** {q['question']}", ""]
        if q["answerable"]:
            lines += ["**Grader: expected facts**"] + [f"- {'✅' if f['present'] else '❌'} {f['fact']}" for f in g["facts"]]
        else:
            lines += [f"**Out of scope.** Grader says it declined: {'✅ yes' if g['declined'] else '❌ no'}"]
        lines += ["", "**Grader: legal claims**"] + [
            f"- {'✅' if c['supported'] else '❌'} {c['claim']}" + ("" if c["supported"] else "  ← *flagged unsupported*")
            for c in g["claims"]] + ["", f"**Grader note:** {g['notes']}", "",
            "<details><summary>Full answer</summary>", "", row["answer"], "", "</details>", "",
            "**Your verdict:** ☐ grader right  ☐ grader wrong. Which verdict and why: ", ""]
    REVIEW_FILE.parent.mkdir(exist_ok=True)
    REVIEW_FILE.write_text("\n".join(lines), encoding="utf-8")
    print(f"Wrote {REVIEW_FILE.relative_to(REVIEW_FILE.parent.parent.parent)}")


if __name__ == "__main__":
    main()
