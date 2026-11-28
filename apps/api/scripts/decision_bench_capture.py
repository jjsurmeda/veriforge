"""The api with Jev as the engine, recording every decision payload (measurement only).

`shadow_api.py` logs each batch's answers but not the `(state, questions)`
behind them, so its logs cannot be replayed. This launcher installs the same
call-log wrappers and, inside them, one extra wrapper on `JevClient.decide`
that writes a `type=payload` record (same `call` id) with the state and the
questions. `decision_bench.py replay` sends those payloads to each candidate.

No shadow judge runs: set `SHADOW_SAMPLE_RATE=0` so the fallback engine is not
called. Run from `apps/api`, with the root `.env` loaded:

    SHADOW_CALL_LOG=.data/decbench/capture.jsonl SHADOW_PORT=8124 \
        python -m scripts.decision_bench_capture
"""

import os
import sys
from pathlib import Path
from typing import Any

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import uvicorn

from decisions import jev as jev_mod
from decisions.fallback import FallbackEngine
from decisions.jev import JevClient
from scripts import shadow_api


def _wrap_payload(cls: Any) -> None:
    original = cls.decide

    async def decide(self: Any, *, state: Any, questions: dict[str, Any]) -> Any:
        call = shadow_api.CALL.get()
        if call is not None:
            shadow_api._emit(
                {
                    "type": "payload",
                    "call": call["call"],
                    "stage": call.get("stage"),
                    "state": state,
                    "questions": {k: q.model_dump(mode="json") for k, q in questions.items()},
                }
            )
        return await original(self, state=state, questions=questions)

    cls.decide = decide


def main() -> None:
    shadow_api.LOG.parent.mkdir(parents=True, exist_ok=True)
    # The payload wrapper goes on first so it runs INSIDE shadow_api's wrapper,
    # where the call record (and its id) is already the current context.
    _wrap_payload(JevClient)
    shadow_api._wrap_decide(JevClient, "jev")
    shadow_api._wrap_decide(FallbackEngine, "judge")
    shadow_api._wrap_shadow()
    shadow_api._wrap_litellm()
    shadow_api._wrap_usage()
    jev_mod.generation_id_sink = shadow_api._jev_sink
    uvicorn.run(
        "main:app",
        host="127.0.0.1",
        port=int(os.environ.get("SHADOW_PORT", "8124")),
        log_level="info",
    )


if __name__ == "__main__":
    main()
