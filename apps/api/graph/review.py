"""Reviewer (TRD §10, TR-2/TR-3/TR-7): claim extraction → Jev claim
verdicts → faithfulness / min-support / citation-precision → optional
single revision pass.

The scoring math here is the eval gate's core signal (TRD §15), so the
pure functions (`score_review`, `plan_delivery`, verdict→p mapping) carry
Critical-tier unit coverage in tests/graph/test_review.py — everything
I/O-ish (LLM extraction, Jev batches, revision call) is mockable via
`complete_fn` / `engine`, per the LangGraph node-test rule in testing.md.
"""

import difflib
import json
import logging
import re
from dataclasses import dataclass, field
from typing import Any

from decisions.engine import DecisionUnavailable, EngineProtocol
from graph.generate import SOURCE_MAX_CHARS
from prompts.load import load_prompt
from providers.llm import complete
from retrieval.context import count_tokens
from retrieval.expand import ExpandedContext
from schemas.decisions import Answer, Choice, Question
from textkit import detect_language

logger = logging.getLogger(__name__)

VERDICT_OPTIONS = ["supported", "partial", "unsupported", "contradicted"]
PARTIAL_CREDIT = 0.5
REVISION_MIN_SUPPORT = 0.5
BATCH_TOKEN_BUDGET = 28_000
_CHUNK_CAP = 2000
# A claim is checked against the cited source as long as the generator saw it
# (KI-97: the 2000-char cut hid the decisive phrase and revision deleted true claims).
_CITED_SOURCE_CHARS = SOURCE_MAX_CHARS

_FENCE_RE = re.compile(r"^```(?:json)?\s*(.*?)\s*```$", re.DOTALL)
_CITATION_RE = re.compile(r"\[(\d{1,2})\]")
# A claim that asserts the sources LACK something ("the sources do
# not say X", "no mention of X in the sources"). Such a claim is verified
# the other way round — the passages are the evidence, and any passage that
# states X contradicts the claim. English phrasings only: the proxy-labelled
# answer sheet is English, and a multilingual absence regex is a separate
# piece of work (the reviewer still flags these via the normal verdict when
# the extractor cites them).
_ABSENCE_CLAIM_RE = re.compile(
    r"""
    (?:
        (?:the\s+)?(?:sources?|passages?|cited\s+sources?|documents?|texts?|
                    provided\s+sources?|retrieved\s+sources?)\s+
        (?:do\s+not|does\s+not|don'?t|did\s+not|didn'?t|fail(?:s)?\s+to|
            lack(?:s)?|omit(?:s)?)
      |
        (?:no|not\s+any|there\s+is\s+no)\s+(?:any\s+)?
        (?:mention|reference|information|details?|data|guidance)\s+
        (?:of|about|regarding|for|on|in|covering|concerning|specific\s+to|
            beyond)
    )
    """,
    re.IGNORECASE | re.VERBOSE,
)


@dataclass(frozen=True)
class ExtractedClaim:
    claim_id: str
    text: str
    citation_ids: list[int]
    is_factual: bool


@dataclass
class VerifiedClaim:
    claim: ExtractedClaim
    verdict: str
    p_supported: float
    engine: str


@dataclass(frozen=True)
class ReviewScores:
    faithfulness: float
    min_support: float
    citation_precision: float


@dataclass
class ReviewResult:
    claims: list[VerifiedClaim] = field(default_factory=list)
    scores: ReviewScores | None = None
    revised_text: str | None = None
    diff: str | None = None


def _strip_fence(text: str) -> str:
    stripped = text.strip()
    match = _FENCE_RE.match(stripped)
    return match.group(1).strip() if match is not None else stripped


def _p_for_verdict(verdict: str, answer: Answer) -> float:
    if verdict == "supported":
        probability = answer.probabilities.get("supported") if answer.probabilities else None
        if probability is None:
            probability = answer.probability
        return probability if probability is not None else 1.0
    if verdict == "partial":
        return PARTIAL_CREDIT
    return 0.0


def score_review(claims: list[VerifiedClaim], citation_count: int) -> ReviewScores:
    """Faithfulness = (supported + 0.5*partial) / factual claims (TRD §10).
    Zero factual claims (abstention, greeting) scores a perfect 1.0 — an
    answer asserting nothing cannot be unfaithful."""
    factual = [c for c in claims if c.claim.is_factual]
    if not factual:
        return ReviewScores(faithfulness=1.0, min_support=1.0, citation_precision=1.0)
    supported = sum(1 for c in factual if c.verdict == "supported")
    partial = sum(1 for c in factual if c.verdict == "partial")
    faithfulness = (supported + PARTIAL_CREDIT * partial) / len(factual)
    min_support = min(c.p_supported for c in factual)
    pairs = [(claim, n) for claim in factual for n in claim.claim.citation_ids]
    if pairs:
        supporting = sum(1 for claim, _ in pairs if claim.verdict == "supported")
        precision = supporting / len(pairs)
    else:
        precision = 0.0 if citation_count else 1.0
    return ReviewScores(faithfulness, min_support, precision)


def plan_delivery(
    *, mode: str, risk: str, evidence_p: float | None, stream_line: float
) -> str:
    """'hold' (verify before delivery) or 'stream' (deliver, review after)
    per TRD §10's risk-based delivery table (ADR-006 item 4).

    The band replaces the old ±0.1 rule: an answer whose graded evidence
    under the stream line is held under the verifying step until IsUse
    passes; at or above the line it streams (and a failed IsUse retracts
    it, `answer.retract`). High-risk intents hold however graded the run
    was; the line only sets where a low-risk, clearly-evidenced Auto
    answer may skip the hand-off. The evidence floor plays no part here —
    a run below it never plans, it abstains first."""
    if mode == "deep":
        return "hold"
    if mode == "fast":
        return "stream"
    if risk == "high":
        return "hold"
    if evidence_p is None or evidence_p < stream_line:
        return "hold"
    return "stream"


# With the v2 extraction prompt's worked example, gpt-4o-mini
# sometimes echoes the "[JSON claims]" completion marker from the template
# ahead of the list. That prefix silently parsed to zero claims — an empty
# extraction scores a perfect 1.0 faithfulness, so the label is stripped.
_JSON_CLAIMS_LABEL = re.compile(r"^\s*\[JSON claims\]\s*")
_TRAILING_COMMA_RE = re.compile(r",\s*([}\]])")


def _decode_claims_payload(text: str) -> list[object] | None:
    """Parse a JSON array of claims (or `{"claims": [...]}`), tolerating
    leading/trailing commentary, code fences, and trailing commas.

    Does NOT accept a bare single object like `{"claim": ...}` — callers
    expect an array (or `{"claims": [...]}`) and reject malformed shapes.
    """
    cleaned = _JSON_CLAIMS_LABEL.sub("", _strip_fence(text), count=1).strip()
    if not cleaned:
        return None

    for candidate in (cleaned, _TRAILING_COMMA_RE.sub(r"\1", cleaned)):
        try:
            data = json.loads(candidate)
        except json.JSONDecodeError:
            continue
        if isinstance(data, list):
            return data
        if isinstance(data, dict):
            nested = data.get("claims")
            if isinstance(nested, list):
                return list(nested)
        return None

    # Scan for an embedded JSON array (e.g. prose + fenced or inline `[...]`).
    # Require at least one claim dict so an inner `[1]` citation_ids list is
    # never mistaken for the outer claims array.
    decoder = json.JSONDecoder()
    for source in (_TRAILING_COMMA_RE.sub(r"\1", cleaned), cleaned):
        idx = source.find("[")
        while idx != -1:
            try:
                value, _ = decoder.raw_decode(source, idx)
            except json.JSONDecodeError:
                idx = source.find("[", idx + 1)
                continue
            if isinstance(value, list) and any(
                isinstance(item, dict) and isinstance(item.get("claim"), str) for item in value
            ):
                return value
            idx = source.find("[", idx + 1)

    # Last resort: if the response started a JSON array (`[`) that was
    # truncated or had one malformed entry (e.g. unescaped quotes in a code
    # snippet), salvage every valid claim object inside it.
    array_start = cleaned.find("[")
    if array_start != -1:
        salvaged: list[object] = []
        pos = cleaned.find("{", array_start)
        while pos != -1:
            try:
                obj, end = decoder.raw_decode(cleaned, pos)
            except json.JSONDecodeError:
                pos = cleaned.find("{", pos + 1)
                continue
            if isinstance(obj, dict) and isinstance(obj.get("claim"), str):
                salvaged.append(obj)
            pos = cleaned.find("{", end)
        if salvaged:
            logger.warning(
                "claim_extraction JSON was partially malformed; salvaged %d claims",
                len(salvaged),
            )
            return salvaged

    return None


def parse_claims(response: str) -> list[ExtractedClaim]:
    data = _decode_claims_payload(response)
    if data is None:
        if response.strip():
            logger.warning(
                "claim_extraction parse failed; raw prefix=%r",
                response.strip()[:200],
            )
        return []
    claims: list[ExtractedClaim] = []
    for i, row in enumerate(data):
        if not isinstance(row, dict) or not isinstance(row.get("claim"), str):
            continue
        raw_ids = row.get("citation_ids", [])
        ids = [int(n) for n in raw_ids if isinstance(n, (int, float))]
        claims.append(
            ExtractedClaim(
                claim_id=f"c{i + 1}",
                text=row["claim"],
                citation_ids=sorted({n for n in ids if n >= 1}),
                is_factual=bool(row.get("is_factual", True)),
            )
        )
    return claims


def _citation_only_claim(answer: str) -> ExtractedClaim | None:
    citation_ids = sorted({int(n) for n in _CITATION_RE.findall(answer)})
    if not citation_ids or re.sub(r"[\W_]+", "", _CITATION_RE.sub("", answer)):
        return None
    return ExtractedClaim("c1", answer.strip(), citation_ids, True)


async def extract_claims(
    *, answer: str, small_model: str, complete_fn: Any = complete
) -> list[ExtractedClaim]:
    """Read the claims out of a finished answer.

    temperature=0: this parses an answer into claims, it does not
    write prose, and the claim list is the denominator of the faithfulness
    mean (TRD §10 step 3). Left at the provider default, 4 of 20 fast20 items
    re-split their claims between runs — the same fact asserted with and
    without a citation marker moves the score, not the judging.
    """
    prompt = load_prompt("claim_extraction.md").replace("{answer}", answer)
    response = await complete_fn(
        litellm_model=small_model,
        messages=[{"role": "system", "content": prompt}, {"role": "user", "content": answer}],
        metadata={"job": "claim_extraction", "role": "claim_extractor"},
        temperature=0,
    )
    return parse_claims(response)


def _claim_question(claim: ExtractedClaim, contexts: list[ExpandedContext]) -> Choice:
    cited: list[str] = []
    for n in claim.citation_ids:
        if 1 <= n <= len(contexts):
            cited.append(f"[{n}] {contexts[n - 1].context_text[:_CITED_SOURCE_CHARS]}")
    state_text = "\n\n".join(cited) if cited else "(no cited source — uncited claim)"
    return Choice(
        prompt=(
            "Verify one claim against its cited sources. Judge ONLY whether "
            "the sources support the claim: supported (fully), partial "
            "(directionally right but overstated or incomplete), unsupported "
            "(nothing in the sources), or contradicted (sources say the "
            f"opposite).\n\n[Claim]\n{claim.text}\n\n[Cited sources]\n{state_text}"
        ),
        options=VERDICT_OPTIONS,
        criteria="evidence support",
    )


def is_absence_claim(claim: ExtractedClaim) -> bool:
    """Does this claim assert that the sources lack something?"""
    return bool(_ABSENCE_CLAIM_RE.search(claim.text))


def _absence_question(
    claim: ExtractedClaim,
    contexts: list[ExpandedContext],
    answer: str = "",
) -> Choice:
    """Verify an absence claim against ALL the passages, not just the
    cited ones — the claimed absence is about the whole evidence, and the
    citation marker on such a sentence is unreliable (the false absences in
    the P1b sheet all cited the passage they summarised, while the missing
    fact sat in a different one). The verdict runs the other way round: a
    passage that states the claimed-missing thing contradicts the claim.

    When the answer is given, the question carries it too: recorded absence
    sentences hedge the missing thing ("details specific to the X model",
    "warranty types", "beyond this information") and the hedge's referent is
    the answer itself. Without it the judge answers the literal hedged
    qualifier — it missed the real absences on P2a measure rows 17/20
    ("model-specific", "types") and contradicted the true one on row 24
    ("other components" had no referent at all). Judged against what the
    answer already states, "the sources say nothing more about the subject"
    is checkable. Without an answer, the original question is unchanged."""
    passages = _sources_block(contexts) or "(no sources retrieved)"
    if not answer:
        # Byte-identical to the original KI-53 question, so callers that
        # verify individual claims without the reply (item-2 measure, the
        # seeded-claims script) keep their baselines unperturbed.
        return Choice(
            prompt=(
                "Verify one absence claim against the sources. The claim asserts "
                "that the sources do NOT say or contain something. Judge ONLY "
                "that asserted absence: if any source states or contains that "
                "something, the claim is contradicted. If no source states or "
                "contains it, the claim is supported. A source that mentions the "
                "subject while staying silent on the specific thing does not "
                "contradict the claim.\n\n"
                f"[Claim]\n{claim.text}\n\n"
                "[Sources]\n" + passages
            ),
            options=VERDICT_OPTIONS,
            criteria="evidence support",
        )
    header = (
        "Verify one absence claim against the sources. The claim, from the "
        "answer below, asserts that the sources do NOT say or contain "
        "something.\n\n[Answer]\n" + answer[:_CHUNK_CAP] + "\n\n"
    )
    rules = (
        "Judge ONLY that asserted absence, in three steps.\n"
        "Step 1 — Identify the topic the claim is about. Take the most "
        "specific topic the claim names ('charging details for the "
        "AW-2000-X', 'warranty terms', 'package components', 'the "
        "disposal process'). A bare trailing hedge — 'or details', 'or "
        "information', 'beyond this information' — is NOT a topic: it "
        "only means 'anything else about the named topic'. So 'other "
        "components or details' means 'other package components', not "
        "'other facts about the product'. Read the topic no narrower "
        "than the claim's own qualifiers: a 'specific to the X model' "
        "hedge still covers that model's unmarked details.\n"
        "Step 2 — Ask: does any source state a fact about that topic that "
        "the answer does not already state? A fact about a different "
        "topic — the device's weight or dimensions, its ratings, battery "
        "or power figures, warranty terms, shipping or returns policies, "
        "part-replacement timing — does not count, even when it sits in "
        "the same source as the named topic.\n"
        "Step 3 — If some source states such a fact: contradicted. If no "
        "source does: supported. A source that only repeats what the "
        "answer already states does not contradict the claim."
    )
    return Choice(
        prompt=header + f"[Claim]\n{claim.text}\n\n" + rules + "\n\n[Sources]\n" + passages,
        options=VERDICT_OPTIONS,
        criteria="evidence support",
    )


def _verdict_question(
    claim: ExtractedClaim,
    contexts: list[ExpandedContext],
    answer: str = "",
) -> Choice:
    """The claim-verdict question for one claim: the absence question when
    the claim asserts a source absence, the standard support
    question otherwise. Same call, same options — only the framing and the
    evidence block change. `answer` only ever reaches the absence question
    (the hedge's referent); the standard question is untouched."""
    if is_absence_claim(claim):
        return _absence_question(claim, contexts, answer)
    return _claim_question(claim, contexts)


def batch_claims(
    to_verify: list[ExtractedClaim],
    contexts: list[ExpandedContext],
    answer: str = "",
) -> list[list[ExtractedClaim]]:
    """Split into batches whose question text fits one Jev call (<28K
    tokens, TRD §10 step 2). A single claim larger than the budget gets
    its own batch — truncation already caps each chunk. Token counts are
    measured on the question that will actually be sent (KI-53: an
    absence claim carries every passage, not just the cited ones; P2a
    item 1: it also carries the answer when one is given)."""
    batches: list[list[ExtractedClaim]] = []
    current: list[ExtractedClaim] = []
    current_tokens = 0
    for claim in to_verify:
        tokens = count_tokens(_verdict_question(claim, contexts, answer).prompt)
        if current and current_tokens + tokens > BATCH_TOKEN_BUDGET:
            batches.append(current)
            current, current_tokens = [], 0
        current.append(claim)
        current_tokens += tokens
    if current:
        batches.append(current)
    return batches


async def verify_claims(
    engine: EngineProtocol,
    *,
    run_id: str,
    claims: list[ExtractedClaim],
    contexts: list[ExpandedContext],
    citation_count: int,
    answer: str = "",
) -> tuple[list[VerifiedClaim], list[Answer]]:
    """Uncited factual claims score unsupported with no Jev call (TRD §10
    step 3); cited factual claims go through batched `claim_verdict`
    Choices. Non-factual claims pass through unscored.

    An absence claim ("the sources do not say X") is the one factual
    claim that is checked even without a citation — the passages are its
    evidence, and a false absence is exactly what the citation cannot
    surface. It rides the same batched `decide` call, so an answer without
    absence claims makes exactly the calls it always made. `answer` is the
    reply the claims were extracted from: absence claims carry it in their
    question, because the claim's hedge ("beyond this information") is
    referential to the reply (P2a item 1). It changes nothing else."""
    verified: list[VerifiedClaim] = []
    answers: list[Answer] = []
    for claim in claims:
        if not claim.is_factual:
            verified.append(VerifiedClaim(claim, "skipped", 0.0, "n/a"))
        elif not claim.citation_ids and not is_absence_claim(claim):
            verified.append(VerifiedClaim(claim, "unsupported", 0.0, "n/a"))

    to_verify = [
        c for c in claims if c.is_factual and (c.citation_ids or is_absence_claim(c))
    ]
    for batch in batch_claims(to_verify, contexts, answer):
        questions: dict[str, Question] = {
            claim.claim_id: _verdict_question(claim, contexts, answer) for claim in batch
        }
        try:
            batch_answers = await engine.decide(
                state={"run_id": run_id, "kind": "claim_verdict"}, questions=questions
            )
        except DecisionUnavailable as exc:
            # The reviewer degrades to "unverified", which is the branch it
            # already takes for a claim Jev did not answer and for one whose
            # verdict it could not parse (KI-57). It does not degrade to
            # "supported": an unreachable grader is not evidence for a claim.
            logger.warning("decision layer unavailable at claim_verdict (%s)", exc)
            batch_answers = {}
        for claim in batch:
            decision = batch_answers.get(claim.claim_id)
            verdict = str(decision.value) if decision is not None else "unsupported"
            if verdict not in VERDICT_OPTIONS:
                verdict = "unsupported"
            p = _p_for_verdict(verdict, decision) if decision is not None else 0.0
            engine_name = decision.engine if decision is not None else "n/a"
            verified.append(VerifiedClaim(claim, verdict, p, engine_name))
            if decision is not None:
                answers.append(decision)

    ordered = {c.claim_id: i for i, c in enumerate(claims)}
    verified.sort(key=lambda v: ordered[v.claim.claim_id])
    return verified, answers


def _flagged(claims: list[VerifiedClaim]) -> list[VerifiedClaim]:
    return [
        c
        for c in claims
        if c.claim.is_factual
        and (c.verdict == "contradicted" or c.p_supported < REVISION_MIN_SUPPORT)
    ]


def _needs_revision(claims: list[VerifiedClaim]) -> bool:
    factual = [c for c in claims if c.claim.is_factual]
    if any(c.verdict == "contradicted" for c in factual):
        return True
    return bool(factual) and min(c.p_supported for c in factual) < REVISION_MIN_SUPPORT


def _sources_block(contexts: list[ExpandedContext]) -> str:
    return "\n\n".join(
        f"[{i + 1}] {context.context_text[:_CHUNK_CAP]}" for i, context in enumerate(contexts)
    )


async def revise_answer(
    *,
    answer: str,
    flagged: list[VerifiedClaim],
    contexts: list[ExpandedContext],
    litellm_model: str,
    complete_fn: Any = complete,
) -> str | None:
    if not flagged:
        return None
    prompt = (
        load_prompt("revision.md")
        .replace("{answer}", answer)
        .replace(
            "{flagged}",
            "\n".join(f"- {c.claim.text} ({c.verdict})" for c in flagged),
        )
        .replace("{sources}", _sources_block(contexts))
    )
    revised = await complete_fn(
        litellm_model=litellm_model,
        messages=[{"role": "system", "content": prompt}],
        metadata={"job": "revision", "role": "rewriter"},
    )
    revised_text = str(revised).strip()
    if not revised_text or revised_text == answer.strip():
        return None
    # A revision is the answer the user is shown, so it must still be an answer
    # in the user's language. The R2a final check-work delivered a Portuguese
    # "this text cannot be revised" for a French summary question (broad-bovary);
    # a revision in another language than the draft is the rewriter refusing, not
    # revising, and the draft stands.
    draft_language, revised_language = detect_language(answer), detect_language(revised_text)
    if draft_language and revised_language and draft_language != revised_language:
        return None
    return revised_text


def make_diff(original: str, revised: str) -> str:
    return "\n".join(
        difflib.unified_diff(original.splitlines(), revised.splitlines(), lineterm="", n=1)
    )


async def review_answer(
    *,
    engine: EngineProtocol,
    run_id: str,
    answer: str,
    contexts: list[ExpandedContext],
    citation_count: int,
    small_model: str,
    litellm_model: str,
    complete_fn: Any = complete,
) -> ReviewResult:
    """Full pipeline: extract → verify → scores → at most one revision
    pass (re-extract + re-verify on the revised text, TRD §10 step 5)."""
    result = ReviewResult()
    citation_only = _citation_only_claim(answer)
    if citation_only is not None:
        unsupported = VerifiedClaim(citation_only, "unsupported", 0.0, "n/a")
        result.claims = [unsupported]
        result.scores = score_review(result.claims, citation_count)
        return result
    claims = await extract_claims(answer=answer, small_model=small_model, complete_fn=complete_fn)
    if not claims:
        return result
    verified, _ = await verify_claims(
        engine,
        run_id=run_id,
        claims=claims,
        contexts=contexts,
        citation_count=citation_count,
        answer=answer,
    )
    result.claims = verified
    result.scores = score_review(verified, citation_count)
    if not _needs_revision(verified):
        return result
    revised = await revise_answer(
        answer=answer,
        flagged=_flagged(verified),
        contexts=contexts,
        litellm_model=litellm_model,
        complete_fn=complete_fn,
    )
    if revised is None:
        return result
    revised_claims = await extract_claims(
        answer=revised, small_model=small_model, complete_fn=complete_fn
    )
    if revised_claims:
        re_verified, _ = await verify_claims(
            engine,
            run_id=run_id,
            claims=revised_claims,
            contexts=contexts,
            citation_count=citation_count,
            answer=revised,
        )
        result.claims = re_verified
        result.scores = score_review(re_verified, citation_count)
    else:
        # The revision is what gets delivered, so scores left over from the
        # original answer would describe text nobody sees. Unmeasured is the
        # honest value, and the eval gate counts it (answers_unscored).
        result.claims = []
        result.scores = None
    result.revised_text = revised
    result.diff = make_diff(answer, revised)
    return result
