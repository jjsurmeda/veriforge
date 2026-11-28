"""Pairing and aggregation of the decision-model bench, with fake engines.

No provider and no database: `replay` runs against a fake `decide`, and the
aggregation takes the dicts the `shadow_api.py` call log uses.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import pytest

from schemas.decisions import Answer, Choice, Noul, Question, Score
from scripts.decision_bench import (
    SCORE_TOLERANCE,
    aggregate,
    agree,
    attach_costs,
    pair_payloads,
    replay,
    row_of,
)

LEVELS = {
    "off-topic": 0.0,
    "related but does not answer the question": 1 / 3,
    "partly answers the question": 2 / 3,
    "fully answers the question": 1.0,
}


def _ans(value: float | str, probs: dict[str, float] | None = None) -> dict[str, Any]:
    return {"value": value, "p": value if isinstance(value, float) else None, "probs": probs}


def _passage(level: str) -> dict[str, Any]:
    return _ans(level, {k: 1.0 if k == level else 0.0 for k in LEVELS})


def _call(
    call: str,
    stage: str,
    answers: dict[str, Any] | None,
    *,
    wall_ms: int = 100,
    usd: float = 0.0,
    **extra: Any,
) -> dict[str, Any]:
    rec: dict[str, Any] = {
        "type": "call",
        "call": call,
        "stage": stage,
        "batch": len(answers or {"x": 0}),
        "wall_ms": wall_ms,
        "usd": usd,
        **extra,
    }
    if answers is None:
        rec["error"] = "JevError: boom"
    else:
        rec["answers"] = answers
    return rec


# --- rows -------------------------------------------------------------------


def test_stages_map_to_the_published_rows_and_controller_has_none() -> None:
    assert row_of("rerank") == "rerank"
    assert row_of("sanitize") == "chunk_injection"
    assert row_of("evidence") == row_of("entity") == row_of("conflict") == "evidence"
    assert row_of("isuse") == "is_use"
    assert row_of("claim_verdict") == "claim_verdict"
    assert row_of("controller") is None
    assert row_of(None) is None


# --- agreement at the shipped thresholds -------------------------------------


def test_noul_agrees_on_the_same_side_of_the_threshold() -> None:
    # is_use threshold 0.47
    assert agree("is_use", _ans(0.50), _ans(0.99))
    assert not agree("is_use", _ans(0.50), _ans(0.40))


def test_choice_needs_an_exact_label() -> None:
    assert agree("c3", _ans("supported"), _ans("supported"))
    assert not agree("c3", _ans("supported"), _ans("unsupported"))


def test_rerank_compares_the_graded_score_at_the_floor() -> None:
    # floor 0.455: "partly answers" is 0.667 (above), "off-topic" 0 (below)
    assert agree(
        "passage_4", _passage("partly answers the question"), _passage("fully answers the question")
    )
    assert not agree("passage_4", _passage("partly answers the question"), _passage("off-topic"))


def test_a_score_without_a_threshold_agrees_within_the_tolerance() -> None:
    assert agree("lexical_weight", _ans(0.50), _ans(0.50 + SCORE_TOLERANCE))
    assert not agree("lexical_weight", _ans(0.50), _ans(0.50 + SCORE_TOLERANCE + 0.05))


# --- aggregation -------------------------------------------------------------


def test_pairs_are_by_payload_and_latency_and_cost_are_per_batch() -> None:
    baseline = [
        _call("b1", "isuse", {"is_use": _ans(0.9)}, wall_ms=500, usd=0.001),
        _call("b2", "isuse", {"is_use": _ans(0.1)}, wall_ms=700, usd=0.001),
    ]
    candidate = [
        _call("c1", "isuse", {"is_use": _ans(0.8)}, wall_ms=200, usd=0.0002, payload="b1"),
        _call("c2", "isuse", {"is_use": _ans(0.9)}, wall_ms=400, usd=0.0002, payload="b2"),
    ]

    row = aggregate(baseline, candidate)["is_use"]

    assert row["batches"] == 2
    assert row["agree"] == 1 and row["pairs"] == 2, "b2 disagrees: 0.1 below, 0.9 above 0.47"
    assert row["baseline_p50_ms"] == 500
    assert row["candidate_p50_ms"] == 200
    assert row["baseline_usd_per_1k"] == pytest.approx(0.002 / 2 * 1000)
    assert row["candidate_usd_per_1k"] == pytest.approx(0.0004 / 2 * 1000)


def test_a_failed_candidate_batch_is_counted_not_paired() -> None:
    baseline = [_call("b1", "rerank", {"passage_0": _passage("off-topic")})]
    candidate = [_call("c1", "rerank", None, payload="b1")]

    row = aggregate(baseline, candidate)["rerank"]

    assert row["candidate_failed"] == 1 and row["candidate_ok"] == 0
    assert row["pairs"] == 0
    assert row["candidate_p50_ms"] is None, "a failed call's wall time is not a latency"


def test_cost_and_latency_are_over_the_batches_both_sides_answered() -> None:
    answers = {"passage_0": _passage("off-topic")}
    baseline = [
        _call("b1", "rerank", answers, wall_ms=100, usd=0.001),
        _call("b2", "rerank", answers, wall_ms=9000, usd=0.009),
    ]
    candidate = [
        _call("c1", "rerank", answers, wall_ms=400, usd=0.002, payload="b1"),
        _call("c2", "rerank", None, payload="b2"),
    ]

    row = aggregate(baseline, candidate)["rerank"]

    assert row["baseline_p50_ms"] == 100, "Jev's slow b2 is not in a row the candidate failed"
    assert row["baseline_usd_per_1k"] == pytest.approx(1.0)
    assert row["candidate_usd_per_1k"] == pytest.approx(2.0), "not 0.002 over both batches"


def test_a_rerank_batch_counts_once_for_latency_but_every_passage_for_agreement() -> None:
    answers = {f"passage_{i}": _passage("fully answers the question") for i in range(5)}
    same = {k: _passage("fully answers the question") for k in answers}
    baseline = [_call("b1", "rerank", answers, wall_ms=800)]
    candidate = [_call("c1", "rerank", same, wall_ms=900, payload="b1")]

    row = aggregate(baseline, candidate)["rerank"]

    assert row["batches"] == 1
    assert row["pairs"] == 5 and row["agree"] == 5


def test_evidence_row_merges_the_entity_and_conflict_stages() -> None:
    baseline = [
        _call("b1", "entity", {"entity_0_0": _ans(0.9)}),
        _call("b2", "conflict", {"conflict_0": _ans(0.1)}),
    ]
    candidate = [
        _call("c1", "entity", {"entity_0_0": _ans(0.8)}, payload="b1"),
        _call("c2", "conflict", {"conflict_0": _ans(0.2)}, payload="b2"),
    ]

    assert aggregate(baseline, candidate)["evidence"]["batches"] == 2


def test_controller_feeds_only_the_all_line() -> None:
    baseline = [_call("b1", "controller", {"controller": _ans("answer")})]
    candidate = [_call("c1", "controller", {"controller": _ans("answer")}, payload="b1")]

    table = aggregate(baseline, candidate)

    assert table["all"]["batches"] == 1
    assert all(table[r]["batches"] == 0 for r in table if r != "all")


def test_a_candidate_call_with_an_unknown_payload_is_ignored() -> None:
    candidate = [_call("c1", "isuse", {"is_use": _ans(0.5)}, payload="nope")]

    assert aggregate([], candidate)["is_use"]["batches"] == 0


# --- cost attachment ---------------------------------------------------------


def test_cost_is_the_sum_of_the_call_generation_records_and_names_the_provider() -> None:
    calls: list[dict[str, Any]] = [
        {"type": "call", "call": "c1"},
        {"type": "gen", "id": "g1", "call": "c1"},
        {"type": "gen", "id": "g2", "call": "c1"},
        {"type": "gen", "id": "g3", "call": "c1"},
    ]
    gens = {
        "g1": {"total_cost": 0.001, "native_tokens_prompt": 100, "provider_name": "Azure"},
        "g2": {"total_cost": 0.002, "native_tokens_prompt": 50, "provider_name": "Azure"},
        "g3": {"unresolved": "404"},
    }

    attach_costs(calls, gens)

    assert calls[0]["usd"] == pytest.approx(0.003)
    assert calls[0]["tokens_in"] == 150
    assert calls[0]["gen_missing"] == 1, "an unresolved id is counted, never guessed"
    assert calls[0]["providers"] == ["Azure"]


# --- payload pairing and replay with fake engines ----------------------------


def test_only_payloads_whose_jev_batch_succeeded_are_replayed() -> None:
    capture = [
        {"type": "payload", "call": "a", "stage": "isuse"},
        {"type": "payload", "call": "b", "stage": "isuse"},
        {"type": "payload", "call": "c", "stage": "isuse"},
        _call("a", "isuse", {"is_use": _ans(0.5)}, engine="jev"),
        _call("b", "isuse", None, engine="jev"),
        _call("c", "isuse", {"is_use": _ans(0.5)}, engine="judge"),
    ]

    assert [p["call"] for p in pair_payloads(capture)] == ["a"]


async def test_replay_sends_every_candidate_the_identical_state_and_questions(
    tmp_path: Path,
) -> None:
    payloads = [
        {
            "type": "payload",
            "call": "j1",
            "stage": "isuse",
            "state": {"kind": "isuse", "q": "who?"},
            "questions": {"is_use": Noul(prompt="useful?").model_dump(mode="json")},
        },
        {
            "type": "payload",
            "call": "j2",
            "stage": "claim_verdict",
            "state": {"kind": "claim_verdict"},
            "questions": {
                "c0": Choice(prompt="verdict", options=["supported", "unsupported"]).model_dump(
                    mode="json"
                ),
                "s0": Score(prompt="how much").model_dump(mode="json"),
            },
        },
    ]
    seen: dict[str, list[tuple[str, dict[str, Any]]]] = {}

    def fake_for(model: str) -> Any:
        async def decide(*, state: Any, questions: dict[str, Question]) -> dict[str, Answer]:
            seen.setdefault(model, []).append(
                (json.dumps(state), {k: q.model_dump(mode="json") for k, q in questions.items()})
            )
            if model == "bad" and "c0" in questions:
                raise RuntimeError("rejects the wire shape")
            return {
                k: Answer(
                    engine="jev",
                    latency_ms=1,
                    value="supported" if isinstance(q, Choice) else 0.5,
                )
                for k, q in questions.items()
            }

        return decide

    outs: dict[str, list[dict[str, Any]]] = {}
    for model in ("good-a", "good-b", "bad"):
        out = tmp_path / f"{model}.jsonl"
        await replay(payloads, model=model, out=out, decide=fake_for(model))
        outs[model] = [json.loads(line) for line in out.read_text().splitlines()]

    def inputs(model: str) -> list[tuple[str, dict[str, Any]]]:
        return sorted(seen[model], key=lambda item: item[0])

    assert inputs("good-a") == inputs("good-b") == inputs("bad")
    assert sorted(r["payload"] for r in outs["good-a"]) == ["j1", "j2"]
    assert all("answers" in r for r in outs["good-a"] + outs["good-b"])
    failed = [r for r in outs["bad"] if "error" in r]
    assert len(failed) == 1 and "rejects the wire shape" in failed[0]["error"]
    assert all(r["wall_ms"] >= 0 for r in outs["bad"]), "a failure still records how long it took"


# --- rerank accuracy against gold passages -------------------------------------


def _rerank_payload(call: str, question: str, passages: list[str]) -> dict[str, Any]:
    questions = {
        f"passage_{i}": {"type": "choice", "prompt": f"[Question]\n{question}\n\n[Passage]\n{p}"}
        for i, p in enumerate(passages)
    }
    return {"type": "payload", "call": call, "stage": "rerank", "state": {}, "questions": questions}


def test_a_candidate_that_drops_a_gold_passage_scores_lower_than_jev() -> None:
    from scripts.decision_bench_accuracy import recall

    turns = {"quote-darcy": "Who says how ardently I admire and love you?"}
    quotes = {"quote-darcy": ["how ardently I admire\nand love you"]}
    capture = [
        _rerank_payload("b1", turns["quote-darcy"], ["how ardently I admire and love you", "x"]),
        _call(
            "b1",
            "rerank",
            {
                "passage_0": _passage("fully answers the question"),
                "passage_1": _passage("off-topic"),
            },
        ),
    ]
    run = [
        _call(
            "c1",
            "rerank",
            {"passage_0": _passage("off-topic"), "passage_1": _passage("off-topic")},
            payload="b1",
        )
    ]

    out = recall(capture, run, turns, quotes)

    assert out == {"batches": 1, "gold": 1, "jev": 1, "candidate": 0}, "quote spans a line break"
