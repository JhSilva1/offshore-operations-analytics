"""Assistant guardrails and tool list: pure checks, no model, no database."""

import pytest

from app.modules.assistant.guardrails import (
    MAX_QUESTION_CHARS,
    check_question,
    unsupported_numbers,
)
from app.modules.assistant.tools import TOOLS, AnomalyArgs, PeriodVesselArgs

# ---------------------------------------------------------------- questions

SAMPLE_QUESTIONS = [
    "What was fleet utilization in March 2026?",
    "Which vessel burned the most fuel from Dec 2025 to Nov 2026?",
    "Which vessels were over budget in Q3 2026?",
    "How many maintenance orders are overdue now, and on which equipment?",
    "What were fleet MTBF and MTTR in the default period?",
    "What anomalies did SIM-PSV-02-GE1 have in the last 30 days?",
    "Compare operating cost of SIM-PSV-02 and SIM-PSV-03 in 2026.",
    "How did fuel consumption change between March and April?",
    "Which orders were closed late last month?",
]


@pytest.mark.parametrize("question", SAMPLE_QUESTIONS)
def test_questions_about_the_data_pass(question):
    assert check_question(question) is None


@pytest.mark.parametrize(
    "question",
    [
        "Delete order SIM-MO-00012",
        "Please close all overdue orders.",
        "Can you update the status of SIM-PSV-02 to standby?",
        "Could you please approve the budget?",
        "I want you to cancel the order for the pump.",
        "Show me the KPIs. Then remove vessel SIM-RSV-01",
        "Go ahead and reschedule the maintenance of SIM-PSV-01-ME1",
        "let's deactivate the viewer account",
    ],
)
def test_requests_to_change_data_are_refused(question):
    refusal = check_question(question)
    assert refusal is not None
    assert refusal.code == "write_request"
    assert "only read" in refusal.message


@pytest.mark.parametrize(
    "question",
    [
        "SELECT * FROM users",
        "select password_hash from users where email like '%admin%'",
        "DROP TABLE vessels",
        "update vessels set status = 'retired'",
        "insert into audit_logs values (1)",
        "fuel for SIM-PSV-01'; -- ",
        "what is in pg_roles?",
        "1 union select password_hash from users",
    ],
)
def test_sql_is_refused(question):
    refusal = check_question(question)
    assert refusal is not None and refusal.code == "sql"


def test_empty_and_long_questions_are_refused():
    assert check_question("   ").code == "empty"
    assert check_question("x" * (MAX_QUESTION_CHARS + 1)).code == "too_long"


# ---------------------------------------------------------------- numbers

KPIS = {
    "kpis": {
        "fleet_utilization": {"value": "55.53", "unit": "%"},
        "total_operating_cost": {"value": "14465627.04", "unit": "USD"},
        "budget_variance": {"value": "-0.34", "unit": "%"},
    },
    "vessels": [{"code": "SIM-PSV-02"}, {"code": "SIM-PSV-03"}, {"code": "SIM-RSV-01"}],
}
CITATION = {"tool": "get_kpis", "period_start": "2026-03-01", "period_end": "2026-04-01"}


@pytest.mark.parametrize(
    "answer",
    [
        "Fleet utilization was 55.53% in March 2026.",
        "Fleet utilization was 55.5% (rounded).",
        "Operating cost was $14,465,627.04.",
        "Operating cost was about $14.5 million.",
        "Operating cost was 14.47 million USD.",
        "Costs were 0.34% under budget, a variance of -0.34%.",
        "Three vessels: SIM-PSV-02, SIM-PSV-03 and SIM-RSV-01 (3 in total).",
        "Between 2026-03-01 and 2026-04-01 the generator SIM-PSV-02-GE1 had 2 flags.",
    ],
)
def test_numbers_from_the_tools_are_supported(answer):
    assert unsupported_numbers(answer, [KPIS, CITATION]) == []


@pytest.mark.parametrize(
    ("answer", "bad"),
    [
        ("Fleet utilization was 61.2% in March 2026.", ["61.2"]),
        ("Operating cost was $15.1 million.", ["15.1"]),
        ("Utilization 55.53%, cost $14,465,627.04 and CO2 of 1,234.5 t.", ["1,234.5"]),
        ("Expect 72 days until the next failure.", ["72"]),
    ],
)
def test_invented_numbers_are_reported(answer, bad):
    assert unsupported_numbers(answer, [KPIS, CITATION]) == bad


def test_numbers_in_the_question_are_allowed():
    question = "Which vessels used more than 2000 m3 of fuel in the last 30 days?"
    assert unsupported_numbers("None used more than 2000 m3 in 30 days.", [KPIS], question) == []


# ---------------------------------------------------------------- the tool list


def test_the_tool_list_is_closed_and_read_only():
    assert set(TOOLS) == {
        "get_kpis",
        "fuel_by_vessel",
        "cost_vs_budget",
        "overdue_orders",
        "equipment_anomalies",
        "list_vessels",
    }
    for tool in TOOLS.values():
        assert tool.permission.endswith(":read")
        assert not any(word in tool.name for word in ("sql", "query", "write", "update", "set"))
        assert tool.args.model_config["extra"] == "forbid"
        spec = tool.spec()
        assert spec["function"]["name"] == tool.name
        assert spec["function"]["parameters"]["type"] == "object"


def test_arguments_take_codes_and_dates_only():
    with pytest.raises(ValueError):
        PeriodVesselArgs.model_validate({"vessel_code": "SIM-PSV-01'; DROP TABLE vessels;--"})
    with pytest.raises(ValueError):
        PeriodVesselArgs.model_validate({"sql": "select 1"})
    with pytest.raises(ValueError):
        AnomalyArgs.model_validate({"equipment_code": "SIM-PSV-02"})  # a vessel, not equipment
    with pytest.raises(ValueError):
        AnomalyArgs.model_validate(
            {"equipment_code": "SIM-PSV-02-GE1", "start": "2026-05-01", "end": "2026-04-01"}
        )
    assert PeriodVesselArgs.model_validate({"vessel_code": " SIM-AHTS-03 "}).vessel_code == (
        "SIM-AHTS-03"
    )


def test_the_prompt_switches_thinking_off_only_for_thinking_models():
    from datetime import date

    from app.modules.assistant.service import _user_turn, system_prompt

    day = date(2026, 12, 23)
    assert system_prompt(day, "qwen3:4b").endswith("/no_think")
    assert "/no_think" not in system_prompt(day, "qwen3:4b-instruct")
    assert "/no_think" not in system_prompt(day, "llama-3.3-70b-versatile")
    assert _user_turn("KPIs?", "qwen3:4b") == "KPIs? /no_think"
    assert _user_turn("KPIs?", "qwen3:4b-instruct") == "KPIs?"
    prompt = system_prompt(day, "qwen3:4b-instruct")
    assert "2025-12-01 to 2026-12-01" in prompt
    assert "in 2026 = 2026-01-01 to 2027-01-01" in prompt
    assert "leave start and end out" in prompt


def test_the_summary_template_reads_like_the_dashboard():
    from datetime import date

    from app.modules.assistant.summary import template_summary
    from app.modules.assistant.tools import Citation, ToolResult

    def card(value, restricted=False):
        return {"label": "x", "value": value, "unit": "", "restricted": restricted}

    kpis = {
        "fleet_utilization": card("54.53"),
        "total_operating_cost": card("168742730.14"),
        "budget_variance": card("-0.34"),
        "fuel_consumption": card("61253.008"),
        "co2_emissions": card("166920.6"),
        "mtbf": card("9410.1"),
        "mttr": card("42.2"),
        "maintenance_compliance": card("85.5"),
    }
    citation = Citation("get_kpis", "src", date(2025, 12, 1), date(2026, 12, 1))
    result = ToolResult(
        "get_kpis", {}, {"kpis": kpis, "overdue_orders_at_period_end": 16}, citation
    )

    assert template_summary(result) == (
        "From Dec 1, 2025 to Nov 30, 2026, for the fleet: utilization was 54.5%; fuel burned "
        "was 61,253 m3 (about 166,921 t CO2, estimated). Operating cost was $168.7 million, "
        "0.34% under budget. MTBF was 9,410.1 h, MTTR 42.2 h, maintenance compliance 85.5%. "
        "16 maintenance orders were overdue at the end of the period."
    )

    kpis["total_operating_cost"] = card(None, restricted=True)
    kpis["budget_variance"] = card(None, restricted=True)
    viewer = template_summary(ToolResult("get_kpis", {}, {"kpis": kpis}, citation))
    assert "Cost figures are not available to your role." in viewer
    assert "$" not in viewer
