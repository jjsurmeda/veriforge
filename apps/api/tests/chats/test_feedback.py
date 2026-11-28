"""Tests for response feedback (CH-10): upsert, clear, ownership, status guards,
hydration on GET /chats/{id}/messages, and GET /admin/feedback."""

from uuid import UUID

import pytest
from httpx import AsyncClient
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from db.models import Chat, Message, Run, User
from db.session import get_session_factory


async def _auth(client: AsyncClient, email: str) -> tuple[dict[str, str], UUID]:
    signup = await client.post("/auth/signup", json={"email": email, "password": "password123"})
    assert signup.status_code == 201, signup.text
    body = signup.json()
    return {"Authorization": f"Bearer {body['access_token']}"}, UUID(body["user"]["id"])


async def _seed_turn(
    session: AsyncSession,
    *,
    user_id: UUID,
    status: str | None = "complete",
    question: str = "What is the warranty period?",
    answer: str = "The warranty period is two years [1].",
    faithfulness: float | None = 0.95,
) -> tuple[UUID, UUID, UUID]:
    chat = Chat(user_id=user_id, title="Feedback test")
    session.add(chat)
    await session.flush()

    user_msg = Message(chat_id=chat.id, role="user", content=question, status="complete")
    assistant_msg = Message(chat_id=chat.id, role="assistant", content=answer, status=status)
    session.add_all([user_msg, assistant_msg])
    await session.flush()

    run = Run(
        message_id=assistant_msg.id,
        mode="auto",
        source="upload",
        model_id="openai/gpt-4o-mini",
        status="completed",
        metrics={"faithfulness": faithfulness} if faithfulness is not None else None,
    )
    session.add(run)
    await session.commit()
    return chat.id, user_msg.id, assistant_msg.id


@pytest.mark.asyncio
async def test_feedback_upsert_switch_and_delete(client: AsyncClient) -> None:
    headers, user_id = await _auth(client, "fb-owner@test.dev")
    async with get_session_factory()() as session:
        chat_id, _, assistant_id = await _seed_turn(session, user_id=user_id)

    # Dislike immediately without reason/comment.
    res = await client.post(
        f"/messages/{assistant_id}/feedback",
        json={"rating": "down"},
        headers=headers,
    )
    assert res.status_code == 200, res.text
    body = res.json()
    assert body["rating"] == "down"
    assert body["reason"] is None
    assert body["comment"] is None

    # Follow-up upsert attaches reason and comment.
    res = await client.post(
        f"/messages/{assistant_id}/feedback",
        json={"rating": "down", "reason": "bad_citations", "comment": "  Citation [1] is wrong  "},
        headers=headers,
    )
    assert res.status_code == 200, res.text
    body = res.json()
    assert body["rating"] == "down"
    assert body["reason"] == "bad_citations"
    assert body["comment"] == "Citation [1] is wrong"

    # Hydrated on GET /chats/{chat_id}/messages.
    msgs = await client.get(f"/chats/{chat_id}/messages", headers=headers)
    assert msgs.status_code == 200
    assistant_out = next(m for m in msgs.json() if m["id"] == str(assistant_id))
    assert assistant_out["feedback"]["rating"] == "down"
    assert assistant_out["feedback"]["reason"] == "bad_citations"
    assert assistant_out["feedback"]["comment"] == "Citation [1] is wrong"

    # Switching to "up" clears stale dislike reason and comment.
    res = await client.post(
        f"/messages/{assistant_id}/feedback",
        json={"rating": "up", "reason": "bad_citations", "comment": "should be cleared"},
        headers=headers,
    )
    assert res.status_code == 200
    body = res.json()
    assert body["rating"] == "up"
    assert body["reason"] is None
    assert body["comment"] is None

    # DELETE clears feedback cleanly.
    deleted = await client.delete(f"/messages/{assistant_id}/feedback", headers=headers)
    assert deleted.status_code == 204
    msgs = await client.get(f"/chats/{chat_id}/messages", headers=headers)
    assistant_out = next(m for m in msgs.json() if m["id"] == str(assistant_id))
    assert assistant_out["feedback"] is None


@pytest.mark.asyncio
async def test_feedback_ownership_and_ratable_guards(client: AsyncClient) -> None:
    owner_headers, owner_id = await _auth(client, "fb-a@test.dev")
    other_headers, _ = await _auth(client, "fb-b@test.dev")
    async with get_session_factory()() as session:
        _, user_msg_id, complete_id = await _seed_turn(session, user_id=owner_id, status="complete")
        _, _, abstained_id = await _seed_turn(session, user_id=owner_id, status="abstained")
        _, _, streaming_id = await _seed_turn(session, user_id=owner_id, status=None)
        _, _, failed_id = await _seed_turn(session, user_id=owner_id, status="failed")

    # Another user gets 404 (never reveals existence).
    res = await client.post(
        f"/messages/{complete_id}/feedback",
        json={"rating": "up"},
        headers=other_headers,
    )
    assert res.status_code == 404

    res = await client.delete(f"/messages/{complete_id}/feedback", headers=other_headers)
    assert res.status_code == 404

    # User messages, streaming messages, and failed messages are refused with 422.
    for unratable_id in (user_msg_id, streaming_id, failed_id):
        res = await client.post(
            f"/messages/{unratable_id}/feedback",
            json={"rating": "down"},
            headers=owner_headers,
        )
        assert res.status_code == 422, f"expected 422 for {unratable_id}, got {res.status_code}"

    # Abstained assistant messages ARE ratable (e.g. wrong_abstention).
    res = await client.post(
        f"/messages/{abstained_id}/feedback",
        json={"rating": "down", "reason": "wrong_abstention"},
        headers=owner_headers,
    )
    assert res.status_code == 200
    assert res.json()["reason"] == "wrong_abstention"


@pytest.mark.asyncio
async def test_admin_feedback_list_and_demo_filter(client: AsyncClient) -> None:
    admin_headers, admin_id = await _auth(client, "fb-admin@test.dev")
    user_headers, user_id = await _auth(client, "fb-user@test.dev")
    demo_headers, demo_id = await _auth(client, "fb-demo@test.dev")

    async with get_session_factory()() as session:
        admin = (await session.execute(select(User).where(User.id == admin_id))).scalar_one()
        admin.role = "admin"
        demo = (await session.execute(select(User).where(User.id == demo_id))).scalar_one()
        demo.role = "demo"
        await session.commit()

        _, _, user_up_id = await _seed_turn(
            session, user_id=user_id, question="Q1", answer="A1", faithfulness=0.98
        )
        _, _, user_down_id = await _seed_turn(
            session, user_id=user_id, question="Q2", answer="A2", faithfulness=0.42
        )
        _, _, demo_down_id = await _seed_turn(
            session, user_id=demo_id, question="Demo Q", answer="Demo A"
        )

    await client.post(
        f"/messages/{user_up_id}/feedback", json={"rating": "up"}, headers=user_headers
    )
    await client.post(
        f"/messages/{user_down_id}/feedback",
        json={"rating": "down", "reason": "missing_context", "comment": "Missed chapter 3"},
        headers=user_headers,
    )
    # Demo users are allowed to submit feedback.
    demo_res = await client.post(
        f"/messages/{demo_down_id}/feedback",
        json={"rating": "down", "reason": "other"},
        headers=demo_headers,
    )
    assert demo_res.status_code == 200

    # Non-admin is forbidden from /admin/feedback.
    forbidden = await client.get("/admin/feedback", headers=user_headers)
    assert forbidden.status_code == 403

    # Default excludes demo accounts.
    res = await client.get("/admin/feedback", headers=admin_headers)
    assert res.status_code == 200, res.text
    data = res.json()
    assert data["summary"]["total"] == 2
    assert data["summary"]["up_count"] == 1
    assert data["summary"]["down_count"] == 1
    assert data["summary"]["up_rate"] == pytest.approx(0.5)
    assert data["summary"]["by_reason"] == {"missing_context": 1}
    assert len(data["items"]) == 2

    # Filtering by rating="down" keeps summary across all non-demo feedback.
    res_down = await client.get("/admin/feedback?rating=down", headers=admin_headers)
    assert res_down.status_code == 200
    down_data = res_down.json()
    assert down_data["summary"]["total"] == 2
    assert len(down_data["items"]) == 1
    item = down_data["items"][0]
    assert item["reason"] == "missing_context"
    assert item["comment"] == "Missed chapter 3"
    assert item["question_snippet"] == "Q2"
    assert item["answer_snippet"] == "A2"
    assert item["faithfulness"] == pytest.approx(0.42)

    # include_demo=true includes demo account feedback.
    res_all = await client.get("/admin/feedback?include_demo=true", headers=admin_headers)
    assert res_all.status_code == 200
    assert res_all.json()["summary"]["total"] == 3
    assert len(res_all.json()["items"]) == 3
