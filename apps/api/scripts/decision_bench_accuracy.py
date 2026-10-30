"""Rerank accuracy of the decision-bench candidates against the books gold passages ($0, offline).

Agreement with Jev says how close a model is to Jev, not whether it is right. The one
decision with ground truth on hand is rerank: `evals/acceptance/answer_passages.json` lists,
per answerable books item, quotes a gold passage contains. A rerank batch is matched to its
item by the question text; a passage is gold when its whitespace-collapsed text contains one
of the item's quotes. The score is whether the model lets each gold passage through the
evidence floor, over the batches Jev and the candidate both answered.

Proxy, not a human judgement: a passage without a quote may still be relevant, so only recall
of gold passages is reported, never precision.

    python -m scripts.decision_bench_accuracy --capture CAP.jsonl --run RUN.jsonl [--run ...]
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path
from typing import Any

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from scripts.decision_bench import _ok, load_log
from scripts.shadow_analyze import rerank_score

FLOOR = 0.455
MIN_MATCH = 0.6
ROOT = Path(__file__).resolve().parents[3]
_QUESTION = re.compile(r"\[Question\]\n(.*?)\n\n\[Passage\]\n(.*)", re.S)


def _words(text: str) -> set[str]:
    return set(re.findall(r"\w+", text.lower()))


def _collapse(text: str) -> str:
    return " ".join(text.split())


def item_for(question: str, turns: dict[str, str]) -> str | None:
    """The item whose last user turn best matches a (possibly rewritten) question."""
    q = _words(question)
    best, best_id = 0.0, None
    for item_id, turn in turns.items():
        t = _words(turn)
        score = len(q & t) / len(q | t) if q | t else 0.0
        if score > best:
            best, best_id = score, item_id
    return best_id if best >= MIN_MATCH else None


def gold_flags(
    payload: dict[str, Any], turns: dict[str, str], quotes: dict[str, list[str]]
) -> dict[str, bool] | None:
    """Per passage key: is it gold. None when the batch's item has no gold quotes."""
    flags: dict[str, bool] = {}
    item_id: str | None = None
    for key, spec in payload["questions"].items():
        m = _QUESTION.search(spec["prompt"])
        if m is None:
            return None
        item_id = item_id or item_for(m.group(1), turns)
        if item_id is None or not quotes.get(item_id):
            return None
        text = _collapse(m.group(2))
        flags[key] = any(_collapse(q) in text for q in quotes[item_id])
    return flags


def recall(
    capture: list[dict[str, Any]],
    run: list[dict[str, Any]],
    turns: dict[str, str],
    quotes: dict[str, list[str]],
) -> dict[str, int]:
    """Gold passages let through the floor by Jev and by the candidate, on shared batches."""
    jev = {c["call"]: c for c in capture if c.get("type") == "call"}
    payloads = {c["call"]: c for c in capture if c.get("type") == "payload"}
    out = {"batches": 0, "gold": 0, "jev": 0, "candidate": 0}
    for c in run:
        b = jev.get(c.get("payload", ""))
        p = payloads.get(c.get("payload", ""))
        if b is None or p is None or p.get("stage") != "rerank" or not (_ok(b) and _ok(c)):
            continue
        flags = gold_flags(p, turns, quotes)
        if not flags:
            continue
        gold = [k for k, g in flags.items() if g and k in b["answers"] and k in c["answers"]]
        if not gold:
            continue
        out["batches"] += 1
        out["gold"] += len(gold)
        out["jev"] += sum(rerank_score(b["answers"][k]) >= FLOOR for k in gold)
        out["candidate"] += sum(rerank_score(c["answers"][k]) >= FLOOR for k in gold)
    return out


def load_gold() -> tuple[dict[str, str], dict[str, list[str]]]:
    books = json.loads((ROOT / "evals/acceptance/books.json").read_text())
    items = books if isinstance(books, list) else books["items"]
    turns = {i["id"]: i["turns"][-1] for i in items if i.get("turns")}
    gold = json.loads((ROOT / "evals/acceptance/answer_passages.json").read_text())["items"]
    return turns, {k: v["quotes"] for k, v in gold.items() if v.get("quotes")}


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--capture", type=Path, required=True)
    ap.add_argument("--run", type=Path, action="append", required=True)
    args = ap.parse_args()
    turns, quotes = load_gold()
    capture = load_log(args.capture)
    print("| Candidate run | Batches | Gold passages | Jev lets through | Candidate lets through |")
    print("|---|---|---|---|---|")
    for path in args.run:
        r = recall(capture, load_log(path), turns, quotes)
        g = r["gold"] or 1
        print(
            f"| {path.stem.removeprefix('run-')} | {r['batches']} | {r['gold']} "
            f"| {r['jev']} ({r['jev'] / g:.0%}) | {r['candidate']} ({r['candidate'] / g:.0%}) |"
        )


if __name__ == "__main__":
    main()
