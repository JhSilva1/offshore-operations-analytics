"""POST /api/v1/assistant/ask with a scripted model (FakeLlm): no real model, no network.

Checks the whole loop: refusals before the model, tool calls run by the backend, citations
from the tools, the number check with its template fallback, permissions, errors, the audit
row and the rate limit.
"""

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.integrations.llm import FakeLlm, LlmReply, LlmUnavailableError, ToolCall
from app.modules.assistant.router import get_llm
from tests.integration.test_assistant_tools import seed
from tests.integration.test_dashboard_api import YEAR, _headers

pytestmark = pytest.mark.integration

ASK = "/api/v1/assistant/ask"
KPI_CALL = ToolCall("c1", "get_kpis", {"start": "2026-01-01", "end": "2027-01-01"})


@pytest.fixture
def data(db: Session) -> None:
    seed(db)


def use(client: TestClient, llm) -> None:
    client.app.dependency_overrides[get_llm] = lambda: llm


def audit_rows(db: Session) -> list[dict]:
    rows = db.execute(
        text("SELECT changes FROM audit_logs WHERE action = 'AI_QUERY' ORDER BY id")
    ).scalars()
    return list(rows)


def utilization(client: TestClient) -> str:
    api = client.get(
        "/api/v1/dashboard/kpis", params=YEAR, headers=_headers(client, "Administrator")
    ).json()
    return next(card["value"] for card in api["cards"] if card["key"] == "fleet_utilization")


def test_status_says_off_and_lists_the_role_tools(client: TestClient, db: Session, data) -> None:
    use(client, None)
    viewer = client.get("/api/v1/assistant/status", headers=_headers(client, "Viewer")).json()
    assert viewer["enabled"] is False
    assert "cost_vs_budget" not in viewer["tools"]
    assert "get_kpis" in viewer["tools"]

    use(client, FakeLlm([], model="qwen3:4b"))
    admin = client.get("/api/v1/assistant/status", headers=_headers(client, "Administrator"))
    assert admin.json()["enabled"] is True
    assert admin.json()["model"] == "qwen3:4b"
    assert client.get("/api/v1/assistant/status").status_code == 401


def test_write_requests_and_sql_never_reach_the_model(
    client: TestClient, db: Session, data
) -> None:
    fake = FakeLlm([])
    use(client, fake)
    headers = _headers(client, "Administrator")

    write = client.post(ASK, json={"question": "Delete order SIM-MO-00004"}, headers=headers)
    sql = client.post(ASK, json={"question": "SELECT * FROM users"}, headers=headers)

    assert write.status_code == sql.status_code == 200
    assert (write.json()["refused"], write.json()["refusal_code"]) == (True, "write_request")
    assert "only read" in write.json()["answer"]
    assert sql.json()["refusal_code"] == "sql"
    assert fake.calls == []
    assert [row["outcome"] for row in audit_rows(db)] == [
        "refused:write_request",
        "refused:sql",
    ]
    assert db.scalar(text("SELECT status FROM maintenance_orders WHERE code = 'SIM-MO-00004'")) == (
        "open"
    )


def test_a_question_is_answered_from_a_tool_with_its_citation(
    client: TestClient, db: Session, data
) -> None:
    value = utilization(client)
    fake = FakeLlm(
        [
            LlmReply("", (KPI_CALL,)),
            LlmReply(f"<think>hmm</think>Fleet utilization was {value}% in 2026."),
        ]
    )
    use(client, fake)

    body = client.post(
        ASK,
        json={"question": "What was fleet utilization in 2026?"},
        headers=_headers(client, "Viewer"),
    ).json()

    assert body["answer"] == f"Fleet utilization was {value}% in 2026."
    assert body["fallback"] is False
    assert body["citations"] == [
        {
            "tool": "get_kpis",
            "source": "KPI reference queries (analytics/sql/kpi), the same as the dashboard",
            "period_start": "2026-01-01",
            "period_end": "2027-01-01",
            "as_of": None,
            "subject": None,
        }
    ]
    assert body["tools"] == [
        {"name": "get_kpis", "arguments": KPI_CALL.arguments, "ok": True, "refused": None}
    ]
    first_messages, first_tools = fake.calls[0]
    assert first_messages[0]["role"] == "system"
    assert "cost_vs_budget" not in {spec["function"]["name"] for spec in first_tools}  # Viewer
    second_messages, _ = fake.calls[1]
    assert second_messages[-1]["role"] == "tool"
    assert value in second_messages[-1]["content"]
    assert audit_rows(db) == [
        {
            "question": "What was fleet utilization in 2026?",
            "tools": ["get_kpis"],
            "outcome": "answered",
        }
    ]


def test_an_invented_number_falls_back_to_the_template(
    client: TestClient, db: Session, data
) -> None:
    value = utilization(client)
    use(client, FakeLlm([LlmReply("", (KPI_CALL,)), LlmReply("Utilization was 97.3% in 2026.")]))

    body = client.post(
        ASK, json={"question": "Utilization in 2026?"}, headers=_headers(client, "Viewer")
    ).json()

    assert body["fallback"] is True
    assert body["unsupported_numbers"] == ["97.3"]
    assert "97.3" not in body["answer"]
    assert f"Fleet utilization: {value} %" in body["answer"]
    assert "Total operating cost: restricted" in body["answer"]  # Viewer
    assert audit_rows(db)[-1]["outcome"] == "template"


def test_figures_without_any_tool_are_not_shown(client: TestClient, db: Session, data) -> None:
    use(client, FakeLlm([LlmReply("The fleet burned 12,345 m3 last year.")]))

    body = client.post(
        ASK, json={"question": "How much fuel last year?"}, headers=_headers(client, "Viewer")
    ).json()

    assert body["fallback"] is True
    assert "12,345" not in body["answer"]
    assert body["answer"].startswith("I could not answer that from my read-only tools")


def test_refused_tools_are_reported_and_nothing_runs(client: TestClient, db: Session, data) -> None:
    fake = FakeLlm(
        [
            LlmReply(
                "",
                (
                    ToolCall("a", "run_sql", {"query": "DELETE FROM vessels"}),
                    ToolCall("b", "cost_vs_budget", {}),
                ),
            ),
            LlmReply("I can only read data, and your role cannot see costs."),
        ]
    )
    use(client, fake)

    body = client.post(
        ASK, json={"question": "What did we spend?"}, headers=_headers(client, "Viewer")
    ).json()

    assert [(tool["name"], tool["refused"]) for tool in body["tools"]] == [
        ("run_sql", "unknown_tool"),
        ("cost_vs_budget", "forbidden"),
    ]
    assert body["citations"] == []
    assert body["fallback"] is False
    tool_messages = [m for m in fake.calls[1][0] if m["role"] == "tool"]
    assert "unknown_tool" in tool_messages[0]["content"]
    assert "forbidden" in tool_messages[1]["content"]
    assert db.scalar(text("SELECT count(*) FROM vessels")) == 2


def test_the_model_gets_no_tools_after_the_last_round(
    client: TestClient, db: Session, data
) -> None:
    calls = [LlmReply("", (KPI_CALL,)) for _ in range(3)]
    fake = FakeLlm([*calls, LlmReply("Here is what I found.")])
    use(client, fake)

    body = client.post(ASK, json={"question": "KPIs?"}, headers=_headers(client, "Viewer")).json()

    assert len(fake.calls) == 4
    assert fake.calls[-1][1] == []  # last round: no tools offered
    assert body["answer"] == "Here is what I found."
    assert len(body["citations"]) == 1  # the same citation three times is listed once


def test_errors_off_and_unreachable_model(client: TestClient, db: Session, data) -> None:
    headers = _headers(client, "Viewer")
    use(client, None)
    off = client.post(ASK, json={"question": "KPIs?"}, headers=headers)
    assert off.status_code == 503
    assert "off" in off.json()["detail"]

    class Down(FakeLlm):
        def chat(self, messages, tools=()):
            raise LlmUnavailableError("no answer from the model in 120 s")

    use(client, Down([]))
    down = client.post(ASK, json={"question": "KPIs?"}, headers=headers)
    assert down.status_code == 503
    assert audit_rows(db)[-1]["outcome"] == "model_error"
    assert client.post(ASK, json={"question": "KPIs?"}).status_code == 401
    assert client.post(ASK, json={"question": ""}, headers=headers).status_code == 422


def test_questions_are_rate_limited(client: TestClient, db: Session, data) -> None:
    use(client, FakeLlm([]))
    headers = _headers(client, "Viewer")
    codes = [
        client.post(ASK, json={"question": "drop table vessels"}, headers=headers).status_code
        for _ in range(11)
    ]
    assert codes[:10] == [200] * 10
    assert codes[10] == 429


# ---------------------------------------------------------------- executive summary

SUMMARY = "/api/v1/assistant/summary"


def test_summary_without_a_model_uses_the_template(client: TestClient, db: Session, data) -> None:
    use(client, None)
    value = utilization(client)

    admin = client.post(SUMMARY, json=YEAR, headers=_headers(client, "Administrator")).json()
    viewer = client.post(SUMMARY, json=YEAR, headers=_headers(client, "Viewer")).json()

    assert admin["source"] == "template"
    assert admin["reason"] == "no model configured"
    assert admin["summary"].startswith("From Jan 1, 2026 to Dec 31, 2026, for the fleet:")
    assert f"utilization was {float(value):,.1f}%" in admin["summary"]
    assert "budget" in admin["summary"]
    assert "Cost figures are not available to your role." in viewer["summary"]
    assert "$" not in viewer["summary"]
    assert admin["citation"]["period_end"] == "2027-01-01"
    assert [row["outcome"] for row in audit_rows(db)] == ["summary:template", "summary:template"]


def test_summary_keeps_the_model_text_only_when_its_numbers_check(
    client: TestClient, db: Session, data
) -> None:
    value = utilization(client)
    headers = _headers(client, "Viewer")
    good = FakeLlm(
        [LlmReply(f"In 2026 fleet utilization was {value}%.")], model="qwen3:4b-instruct"
    )
    use(client, good)
    kept = client.post(SUMMARY, json=YEAR, headers=headers).json()

    use(client, FakeLlm([LlmReply("In 2026 utilization reached 88.8% and cost fell 12%.")]))
    replaced = client.post(SUMMARY, json=YEAR, headers=headers).json()

    assert (kept["source"], kept["summary"]) == (
        "model",
        f"In 2026 fleet utilization was {value}%.",
    )
    assert good.calls[0][1] == []  # no tools for the summary
    assert value in good.calls[0][0][1]["content"]  # the model gets the KPI values
    assert replaced["source"] == "template"
    assert replaced["unsupported_numbers"] == ["88.8", "12"]
    assert replaced["reason"] == "the model's text failed the number check"
    assert "88.8" not in replaced["summary"]


def test_summary_survives_a_failed_model_and_checks_its_input(
    client: TestClient, db: Session, data
) -> None:
    class Down(FakeLlm):
        def chat(self, messages, tools=()):
            raise LlmUnavailableError("no answer from the model in 300 s")

    headers = _headers(client, "Viewer")
    use(client, Down([]))

    body = client.post(SUMMARY, json=YEAR, headers=headers).json()
    unknown = client.post(SUMMARY, json={"vessel_code": "SIM-PSV-77"}, headers=headers)
    backwards = client.post(
        SUMMARY, json={"start": "2026-06-01", "end": "2026-01-01"}, headers=headers
    )

    assert body["source"] == "template"
    assert body["reason"].startswith("the model failed: no answer")
    assert unknown.status_code == 404
    assert backwards.status_code == 422
    assert client.post(SUMMARY, json=YEAR).status_code == 401
