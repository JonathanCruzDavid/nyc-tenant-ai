# Held-out evaluation (protocol)

The main question set (`eval/questions.jsonl`) was used to tune retrieval, prompts and the grader, so its
scores are optimistic. This held-out set is collected **after** the system is frozen and run **once**.

## Rules
1. **Freeze first.** Tag the commit being measured (`git tag holdout-v1`) before collecting questions.
   Don't change retrieval, prompts or the grader until the run is done.
2. **Questions come from outside the project.** Use real renter wording, not questions written while
   reading the statutes:
   - friends, family or classmates who rent in NYC ("what would you ask a tenant lawyer?")
   - public forums or FAQs (paraphrase into a single question; don't copy anything long)
   Aim for 30–60. Keep typos and slang. Include some that the covered laws *don't* answer.
3. **Write them into `raw_questions.txt`,** one per line, before anyone looks at system output.
4. **Label blind.** For each question, record the answering section(s) and key facts from the statute
   text, without running the system. Ideally a second person labels about 10 of them too, to check agreement.
5. **Run once** (`python -m eval.run_answers --batch` on the held-out file) and report the result as-is, with
   Wilson intervals, even if it's worse than the dev set. A later change needs a new held-out set.
