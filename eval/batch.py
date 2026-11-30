"""Generate eval answers with the Message Batches API: half price, results in minutes.

Batch requests can't set `fallbacks`, so a refused answer stays refused (it is
recorded as such). The live app keeps fallbacks on.

A batch that's submitted but not yet collected is remembered in eval/cache/pending-batch-<model>.json,
so an interrupted run picks the same batch back up instead of paying for it twice.
"""

import json
import time
from pathlib import Path

import anthropic

from tenant_ai.answer import Answer, build_params, parse_response
from tenant_ai.retrieve import Passage

CACHE_DIR = Path(__file__).resolve().parent / "cache"


def batch_answers(items: dict[str, tuple[str, list[Passage]]], model: str,
                  client: anthropic.Anthropic, poll_seconds: int = 30) -> dict[str, Answer]:
    """items: cache_key -> (question, passages). Returns cache_key -> Answer."""
    pending_file = CACHE_DIR / f"pending-batch-{model}.json"
    if pending_file.exists():
        batch_id = json.loads(pending_file.read_text())["batch_id"]
        print(f"Resuming batch {batch_id}")
    else:
        requests = [{"custom_id": key, "params": build_params(question, passages, model)}
                    for key, (question, passages) in items.items()]
        batch_id = client.messages.batches.create(requests=requests).id
        CACHE_DIR.mkdir(exist_ok=True)
        pending_file.write_text(json.dumps({"batch_id": batch_id}))
        print(f"Submitted batch {batch_id} with {len(requests)} requests")

    while True:
        batch = client.messages.batches.retrieve(batch_id)
        counts = batch.request_counts
        print(f"  {batch.processing_status}: {counts.succeeded} done, {counts.processing} processing, "
              f"{counts.errored} errored", flush=True)
        if batch.processing_status == "ended":
            break
        time.sleep(poll_seconds)

    answers: dict[str, Answer] = {}
    for item in client.messages.batches.results(batch_id):
        if item.result.type == "succeeded":
            answers[item.custom_id] = parse_response(item.result.message, model, price_factor=0.5)
        else:
            print(f"  {item.custom_id}: {item.result.type}, will be retried next run")
    pending_file.unlink()
    return answers
