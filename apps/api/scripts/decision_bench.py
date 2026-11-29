"""Jev against other decision-API models: replay, pairing and per-area aggregation.

Measurement only, no product code changes. The candidates (OpenRouter
modality `text->decisions`) speak Jev's wire, so they go through `JevClient`
with the model swapped; they do not touch `FallbackEngine` or LiteLLM.

Pairing design (why replay, not a shadow run per candidate): the call log of
`shadow_api.py` records answers but not the `(state, questions)` that
produced them, so old logs cannot be replayed. `decision_bench_capture.py`
serves the api once with Jev as the engine and records every payload next to
Jev's answer. `replay` then sends the SAME recorded payloads to each
candidate, one candidate at a time. Every candidate therefore sees inputs
identical to Jev's, the generator is paid once instead of once per candidate,
and each candidate's latency is measured alone.

    python -m scripts.decision_bench replay --capture CAP.jsonl --model M --out OUT.jsonl
    python -m scripts.shadow_resolve OUT.jsonl            # exact USD per call
    python -m scripts.decision_bench table --capture CAP.jsonl --run OUT.jsonl

The pure functions (`row_of`, `agree`, `aggregate`) take plain dicts shaped
like the `shadow_api.py` call log and are unit-tested with fake engines.
"""

from __future__ import annotations

import argparse
import asyncio
import contextvars
import json
import os
import sys
import time
import uuid
from collections import defaultdict
from collections.abc import Awaitable, Callable
from pathlib import Path
from typing import Any

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from pydantic import TypeAdapter

from config import get_settings
from decisions import fallback as fallback_mod
from decisions import jev as jev_mod
from decisions.fallback import FallbackEngine
from decisions.jev import JevClient, _question_spec, _state_to_text, _truncate_state
from providers import llm as llm_mod
from retrieval.context import count_tokens
from schemas.decisions import Answer, Question
from scripts.shadow_analyze import AREA, area_of, pct, rerank_score

#: The table's rows, in order: (row id, label, the decision stages it covers).
#: Stages are `state["kind"]`. `controller` has no row in the published table;
#: it is counted only in the `all` line.
ROWS: list[tuple[str, str, tuple[str, ...]]] = [
    ("rerank", "rerank (per passage, floor 0.455)", ("rerank",)),
    ("ingress", "ingress / complexity (9 decisions per batch)", ("ingress",)),
    ("chunk_injection", "chunk_injection (sanitize, 0.85)", ("sanitize",)),
    ("evidence", "evidence: conflict (0.60) and entity (0.5)", ("evidence", "conflict", "entity")),
    ("is_use", "IsUse (0.47)", ("isuse",)),
    ("prose_decline", "prose_decline (0.70)", ("prose_decline",)),
    ("output_guard", "output_guard (secrets 0.60, toxicity 0.85)", ("output_guard",)),
    ("claim_verdict", "claim_verdict (exact label)", ("claim_verdict",)),
]
_STAGE_ROW = {stage: row for row, _, stages in ROWS for stage in stages}

#: Per-decision Choice and Score answers are compared like the published table.
SCORE_TOLERANCE = 0.20

_QUESTIONS: TypeAdapter[dict[str, Question]] = TypeAdapter(dict[str, Question])
CALL: contextvars.ContextVar[str | None] = contextvars.ContextVar("bench_call", default=None)


def row_of(stage: str | None) -> str | None:
    """The table row a decision stage belongs to; None for `controller` and unknown stages."""
    return _STAGE_ROW.get(stage or "")


def agree(key: str, a: dict[str, Any], b: dict[str, Any]) -> bool:
    """Whether two engines agree on one decision key, at the shipped thresholds.

    Rules are `shadow_analyze.AREA`'s: a Noul or rerank score agrees when both
    sides fall on the same side of the threshold, a Choice agrees on an exact
    label, and a threshold-less score agrees within 0.20. A key with no AREA
    entry is compared by exact label when its values are strings.
    """
    kind, threshold, _ = AREA.get(area_of(key), ("noul", 0.5, "default 0.5"))
    if kind == "choice" or (isinstance(a.get("value"), str) and kind != "rerank"):
        return str(a["value"]) == str(b["value"])
    if kind == "rerank":
        x, y = rerank_score(a), rerank_score(b)
    else:
        x, y = float(a["value"]), float(b["value"])
    if threshold is None:
        return abs(x - y) <= SCORE_TOLERANCE
    return (x >= threshold) == (y >= threshold)


def _ok(call: dict[str, Any]) -> bool:
    return call.get("type") == "call" and "error" not in call and "answers" in call


def aggregate(
    baseline: list[dict[str, Any]], candidate: list[dict[str, Any]]
) -> dict[str, dict[str, Any]]:
    """Per-row latency, cost and agreement of `candidate` calls against `baseline`.

    `baseline` calls carry `call` (their id); each `candidate` call carries
    `payload` (the baseline call it replayed), so a pair is the same input by
    construction. A call is one `decide()` batch and is the unit of latency
    and cost (a 71-passage rerank counts once). Cost per 1k decisions divides
    by decisions (keys), as in the published table. Agreement counts the keys
    of batches both sides answered. Calls without a row (`controller`) feed
    the `all` line only.
    """
    base_by_id = {c["call"]: c for c in baseline if c.get("type") == "call"}
    out: dict[str, dict[str, Any]] = {}
    for name in [row for row, _, _ in ROWS] + ["all"]:
        cands = [
            c
            for c in candidate
            if c.get("type") == "call"
            and (name == "all" or row_of(c.get("stage")) == name)
            and c.get("payload") in base_by_id
        ]
        bases = [base_by_id[c["payload"]] for c in cands]
        ok_pairs = [(b, c) for b, c in zip(bases, cands, strict=True) if _ok(b) and _ok(c)]
        agree_n = sum(
            agree(k, b["answers"][k], c["answers"][k])
            for b, c in ok_pairs
            for k in b["answers"]
            if k in c["answers"]
        )
        pair_n = sum(1 for b, c in ok_pairs for k in b["answers"] if k in c["answers"])
        # Latency and cost are over the batches both sides answered, so a candidate that
        # rejects the big rerank batches is compared on the small ones Jev also did (clef
        # rerank cost was understated 3.6x when failed batches stayed in the denominator).
        decisions_b = sum(b.get("batch", 0) for b, _ in ok_pairs)
        decisions_c = sum(c.get("batch", 0) for _, c in ok_pairs)
        usd_b = sum(b.get("usd") or 0.0 for b, _ in ok_pairs)
        usd_c = sum(c.get("usd") or 0.0 for _, c in ok_pairs)
        wall_b = [float(b["wall_ms"]) for b, _ in ok_pairs]
        wall_c = [float(c["wall_ms"]) for _, c in ok_pairs]
        out[name] = {
            "batches": len(cands),
            "candidate_ok": sum(_ok(c) for c in cands),
            "candidate_failed": sum(not _ok(c) for c in cands),
            "baseline_p50_ms": pct(wall_b, 0.5),
            "candidate_p50_ms": pct(wall_c, 0.5),
            "candidate_p95_ms": pct(wall_c, 0.95),
            "baseline_usd_per_1k": usd_b / decisions_b * 1000 if decisions_b else None,
            "candidate_usd_per_1k": usd_c / decisions_c * 1000 if decisions_c else None,
            "agree": agree_n,
            "pairs": pair_n,
        }
    return out


def attach_costs(calls: list[dict[str, Any]], gens: dict[str, Any]) -> None:
    """Sum each call's OpenRouter generation records into `usd`, `tokens_in` and `provider`.

    `gens` is the `<log>.gens.json` that `shadow_resolve` writes: the cost is
    the record's `total_cost`, never the usage ledger. Unresolved ids are
    counted in `gen_missing`, not guessed.
    """
    by_call: dict[str, list[str]] = defaultdict(list)
    for rec in calls:
        if rec.get("type") == "gen" and rec.get("id") and rec.get("call"):
            by_call[rec["call"]].append(rec["id"])
    for rec in calls:
        if rec.get("type") != "call":
            continue
        usd = 0.0
        tokens = 0
        missing = 0
        providers: set[str] = set()
        for gid in by_call.get(rec["call"], []):
            g = gens.get(gid)
            if not g or "unresolved" in g:
                missing += 1
                continue
            usd += g.get("total_cost") or 0.0
            tokens += g.get("native_tokens_prompt") or g.get("tokens_prompt") or 0
            if g.get("provider_name"):
                providers.add(g["provider_name"])
        rec["usd"], rec["tokens_in"], rec["gen_missing"] = usd, tokens, missing
        rec["providers"] = sorted(providers)


def load_log(path: Path) -> list[dict[str, Any]]:
    return [json.loads(line) for line in path.read_text().splitlines() if line.strip()]


def pair_payloads(capture: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """The replayable payloads of a capture: its `payload` records whose Jev call succeeded.

    Joined by call id to the capture's Jev `call` record, so a payload whose
    Jev batch failed (no answer to agree with) is not replayed and not paid for.
    """
    ok = {c["call"] for c in capture if _ok(c) and c.get("engine") == "jev"}
    return [p for p in capture if p.get("type") == "payload" and p["call"] in ok]


def _sink(generation_id: str) -> None:
    call = CALL.get()
    if call is not None:
        _emit_gen(call, generation_id)


_OUT: Path | None = None


def _emit(rec: dict[str, Any]) -> None:
    assert _OUT is not None
    with _OUT.open("a") as fh:
        fh.write(json.dumps(rec, default=str) + "\n")


def _emit_gen(call: str, generation_id: str) -> None:
    _emit({"type": "gen", "source": "jev", "id": generation_id, "call": call, "ts": time.time()})


def payload_sizes(state: dict[str, Any] | str, questions: dict[str, Question]) -> dict[str, int]:
    """Tokens in the full state, and in what `JevClient` sends after `_truncate_state`.

    The truncation cap is `jev_max_state_tokens`; `truncated` says whether the
    cap cut anything. Counted with the repo's own counter, which is not the
    candidate's tokenizer, so the figures are approximate.
    """
    settings = get_settings()
    text = state if isinstance(state, str) else _state_to_text(state)
    sent = _truncate_state(state, settings.jev_max_state_tokens)
    spec = json.dumps({k: _question_spec(q) for k, q in questions.items()})
    full = count_tokens(text)
    return {
        "tokens_state_full": full,
        "tokens_state_sent": count_tokens(sent),
        "tokens_questions": count_tokens(spec),
        "truncated": int(full > settings.jev_max_state_tokens),
    }


async def replay(
    payloads: list[dict[str, Any]],
    *,
    model: str,
    out: Path,
    engine: str = "jev",
    concurrency: int = 4,
    timeout_s: float = 120.0,
    decide: Callable[..., Awaitable[dict[str, Answer]]] | None = None,
) -> None:
    """Send every payload to `model` through `JevClient.decide` or `FallbackEngine.decide`.

    Only the model and the HTTP timeout differ from the product's settings:
    the 2 s product timeout would turn a slow answer into a failure and hide
    its latency, so the measurement waits up to `timeout_s`. `decide` is the
    seam the tests fake; by default it is a real `JevClient.decide` (or
    `FallbackEngine.decide` when `engine="fallback"`).
    """
    global _OUT
    _OUT = out
    litellm_model = model if model.startswith("openrouter/") else f"openrouter/{model}"
    settings = get_settings().model_copy(
        update={
            "jev_model": model,
            "jev_timeout_ms": int(timeout_s * 1000),
            "fallback_model": litellm_model,
            "llm_fallback_model": litellm_model,
            "llm_timeout_seconds": timeout_s,
            "llm_concurrency_per_model": max(concurrency, 4),
        }
    )
    real_jev_settings = vars(jev_mod)["get_settings"]
    real_fallback_settings = vars(fallback_mod)["get_settings"]
    real_llm_settings = vars(llm_mod)["get_settings"]
    real_sink = jev_mod.generation_id_sink
    real_acompletion = llm_mod.litellm.acompletion

    if decide is None:
        if engine == "fallback":
            if settings.openrouter_api_key and not os.environ.get("OPENROUTER_API_KEY"):
                os.environ["OPENROUTER_API_KEY"] = settings.openrouter_api_key
            vars(fallback_mod)["get_settings"] = lambda: settings
            vars(llm_mod)["get_settings"] = lambda: settings

            async def _wrapped_acompletion(**kwargs: Any) -> Any:
                started_llm = time.monotonic()
                response = await real_acompletion(**kwargs)
                headers = getattr(response, "_response_headers", None) or {}
                gen_id = headers.get("x-generation-id") or getattr(response, "id", None)
                usage = getattr(response, "usage", None)
                hidden = getattr(response, "_hidden_params", None) or {}
                _emit(
                    {
                        "type": "gen",
                        "source": "litellm",
                        "id": gen_id,
                        "model": str(kwargs.get("model", "")),
                        "call": CALL.get(),
                        "open_ms": round((time.monotonic() - started_llm) * 1000),
                        "usage": usage.model_dump() if usage is not None else None,
                        "response_cost": hidden.get("response_cost"),
                        "ts": time.time(),
                    }
                )
                return response

            llm_mod.litellm.acompletion = _wrapped_acompletion
            decide = FallbackEngine().decide
        else:
            vars(jev_mod)["get_settings"] = lambda: settings
            jev_mod.generation_id_sink = _sink
            decide = JevClient().decide
    gate = asyncio.Semaphore(concurrency)

    async def one(p: dict[str, Any]) -> None:
        questions = _QUESTIONS.validate_python(p["questions"])
        call_id = uuid.uuid4().hex[:12]
        rec: dict[str, Any] = {
            "type": "call",
            "call": call_id,
            "payload": p["call"],
            "engine": model,
            "stage": p.get("stage"),
            "batch": len(questions),
            "keys": list(questions),
            "areas": sorted({area_of(k) for k in questions}),
            "ts": time.time(),
            **payload_sizes(p["state"], questions),
        }
        async with gate:
            token = CALL.set(call_id)
            started = time.monotonic()
            try:
                answers = await decide(state=p["state"], questions=questions)
            except Exception as exc:
                rec["error"] = f"{type(exc).__name__}: {str(exc)[:300]}"
            else:
                rec["answers"] = {
                    k: {"value": a.value, "p": a.probability, "probs": a.probabilities}
                    for k, a in answers.items()
                }
            finally:
                rec["wall_ms"] = round((time.monotonic() - started) * 1000)
                CALL.reset(token)
                _emit(rec)

    try:
        await asyncio.gather(*(one(p) for p in payloads))
    finally:
        vars(jev_mod)["get_settings"] = real_jev_settings
        vars(fallback_mod)["get_settings"] = real_fallback_settings
        vars(llm_mod)["get_settings"] = real_llm_settings
        jev_mod.generation_id_sink = real_sink
        llm_mod.litellm.acompletion = real_acompletion


def _fmt(v: float | None, nd: int = 0) -> str:
    return "n/a" if v is None else f"{v:,.{nd}f}"


def render(table: dict[str, dict[str, Any]]) -> str:
    lines = [
        "| Area | Baseline p50 ms | Candidate p50 ms | Baseline $/1k | Candidate $/1k "
        "| Agreement | OK/failed batches |",
        "|---|---|---|---|---|---|---|",
    ]
    labels = {row: label for row, label, _ in ROWS} | {"all": "all batches"}
    for name, r in table.items():
        agreement = f"{r['agree']}/{r['pairs']}" + (
            f" ({r['agree'] / r['pairs'] * 100:.0f}%)" if r["pairs"] else ""
        )
        lines.append(
            f"| {labels[name]} | {_fmt(r['baseline_p50_ms'])} | {_fmt(r['candidate_p50_ms'])} "
            f"| {_fmt(r['baseline_usd_per_1k'], 3)} | {_fmt(r['candidate_usd_per_1k'], 3)} "
            f"| {agreement} | {r['candidate_ok']}/{r['candidate_failed']} |"
        )
    return "\n".join(lines)


async def _main() -> None:
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd", required=True)
    rp = sub.add_parser("replay")
    rp.add_argument("--capture", type=Path, required=True)
    rp.add_argument("--model", required=True)
    rp.add_argument("--out", type=Path, required=True)
    rp.add_argument("--engine", choices=("jev", "fallback"), default="jev")
    rp.add_argument("--limit", type=int, default=0, help="first N payloads (0 = all)")
    rp.add_argument("--concurrency", type=int, default=4)
    rp.add_argument("--timeout", type=float, default=120.0)
    tp = sub.add_parser("table")
    tp.add_argument("--capture", type=Path, required=True)
    tp.add_argument("--run", type=Path, required=True)
    args = ap.parse_args()
    if args.cmd == "replay":
        payloads = pair_payloads(load_log(args.capture))
        if args.limit:
            payloads = payloads[: args.limit]
        await replay(
            payloads,
            model=args.model,
            out=args.out,
            engine=args.engine,
            concurrency=args.concurrency,
            timeout_s=args.timeout,
        )
        return
    capture = load_log(args.capture)
    run = load_log(args.run)
    for log, path in ((capture, args.capture), (run, args.run)):
        gens_path = path.with_suffix(".gens.json")
        if gens_path.exists():
            attach_costs(log, json.loads(gens_path.read_text()))
    print(render(aggregate(capture, run)))


if __name__ == "__main__":
    asyncio.run(_main())
