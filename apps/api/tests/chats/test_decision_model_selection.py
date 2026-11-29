"""Per-run decision-model selection (full swap for Jev) and the admin allow-lists."""

from typing import Any

import pytest
from httpx import AsyncClient

from runtime import RuntimeSettings
from tests.chats.test_chats_runs import _auth, _make_chat, fake_llm  # noqa: F401


def _runtime(selectable: dict[str, Any]):  # type: ignore[no-untyped-def]
    async def load(_: object) -> RuntimeSettings:
        return RuntimeSettings.from_data(1, {"selectable": selectable})

    return load


async def _post(client: AsyncClient, **extra: object) -> tuple[int, dict[str, Any]]:
    headers = await _auth(client)
    chat_id = await _make_chat(client, headers)
    r = await client.post(
        f"/chats/{chat_id}/runs", json={"message": "say hi", **extra}, headers=headers
    )
    return r.status_code, r.json()


async def test_the_endpoint_lists_the_compared_candidates(client: AsyncClient) -> None:
    headers = await _auth(client)
    rows = (await client.get("/decision-models", headers=headers)).json()
    ids = {row["id"] for row in rows}
    assert {
        "typesafe/jev-1.14",
        "microsoft/microsoft-decision-1",
        "openai/gpt-6-luna-decisions",
        "google/gemini-decision-1",
        "cloudflare/clef",
    } <= ids
    by_id = {row["id"]: row for row in rows}
    assert by_id["typesafe/jev-1.13"]["is_default"] is True
    assert by_id["cloudflare/clef"]["price_in_per_m"] == pytest.approx(0.192)


async def test_the_admin_list_narrows_the_endpoint(
    client: AsyncClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(
        "chats.router.load_active_runtime", _runtime({"decision_models": ["typesafe/jev-1.14"]})
    )
    headers = await _auth(client)
    rows = (await client.get("/decision-models", headers=headers)).json()
    assert [row["id"] for row in rows] == ["typesafe/jev-1.14"]


async def test_a_model_off_the_list_is_refused(
    client: AsyncClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(
        "chats.router.load_active_runtime", _runtime({"decision_models": ["typesafe/jev-1.14"]})
    )
    status, body = await _post(client, decision_model="google/gemini-decision-1")
    assert status == 422 and body["error_code"] == "decision_model_unavailable"


async def test_an_unknown_model_is_refused(client: AsyncClient) -> None:
    status, body = await _post(client, decision_model="nope/not-a-model")
    assert status == 422 and body["error_code"] == "decision_model_unavailable"


async def test_a_reranker_off_the_list_is_refused(
    client: AsyncClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr("chats.router.load_active_runtime", _runtime({"rerankers": ["fused"]}))
    headers = await _auth(client)
    chat_id = await _make_chat(client, headers)
    r = await client.post(
        f"/chats/{chat_id}/runs", json={"message": "hi", "reranker": "jev"}, headers=headers
    )
    assert r.status_code == 422 and r.json()["error_code"] == "reranker_unavailable"
    rows = {r["id"]: r for r in (await client.get("/rerankers", headers=headers)).json()}
    assert rows["fused"]["selectable"] is True and rows["jev"]["selectable"] is False


async def test_the_chosen_model_replaces_the_decision_role_for_the_run(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    from graph import runner
    from quota.usage import get_usage_context

    async def fake_context(_factory: object, _version: object):  # type: ignore[no-untyped-def]
        return (
            RuntimeSettings.from_data(1, {}),
            {"decision_engine": "typesafe/jev-1.13", "small": "x"},
            {},
            {},
        )

    monkeypatch.setattr(runner, "_runtime_context", fake_context)
    from uuid import uuid4

    setup = await runner._setup_run(
        None,  # type: ignore[arg-type]
        run_id=uuid4(),
        user_id=uuid4(),
        quota_remaining_5h=None,
        settings_version=None,
        decision_model="google/gemini-decision-1",
    )
    try:
        context = get_usage_context()
        assert context is not None
        assert await context.resolve_model("typesafe/jev-1.13", "decision_engine") == (
            "google/gemini-decision-1"
        )
        assert context.model_roles["small"] == "x"
    finally:
        from providers.integrations import reset_integration_keys
        from quota.usage import reset_usage_context
        from runtime import reset_runtime_settings

        reset_usage_context(setup.usage_token)
        reset_integration_keys(setup.integration_token)
        reset_runtime_settings(setup.runtime_token)
