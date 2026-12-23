"""Executive summary of a dashboard period (phase 6, step 6.7; ADR-0012 D19).

The figures come from the `get_kpis` tool, the same reference queries as the dashboard cards.
A fixed template always builds a summary from them. When a model is configured, it may reword
the same figures in two or three sentences; its text is kept only if every number in it is
found in the KPIs (rounding allowed). Otherwise, or if the model fails, the template is used.
The model gets no tools and no database access: only the KPI values of this period.
"""

import json
import time
from datetime import date
from decimal import Decimal
from typing import Any

from sqlalchemy.orm import Session

from app.integrations.llm import LlmClient, LlmError
from app.modules.assistant.guardrails import unsupported_numbers
from app.modules.assistant.schemas import CitationOut, ExecutiveSummary
from app.modules.assistant.service import _audit, _clean, _thinks
from app.modules.assistant.tools import ToolResult, run_tool
from app.modules.auth.models import User


def _number(value: str, places: int) -> str:
    return f"{Decimal(value):,.{places}f}"


def _money(value: str) -> str:
    amount = Decimal(value)
    if abs(amount) >= 1_000_000:
        return f"${amount / 1_000_000:,.1f} million"
    return f"${amount:,.0f}"


def _day(value: date | str) -> str:
    day = date.fromisoformat(str(value))
    return f"{day:%b} {day.day}, {day.year}"


def template_summary(result: ToolResult) -> str:
    """Plain sentences from the KPI values; restricted or missing values are left out."""
    kpis = result.data["kpis"]
    citation = result.citation
    last = date.fromordinal(citation.period_end.toordinal() - 1)
    scope = f"vessel {citation.subject}" if citation.subject else "the fleet"

    def value(key: str) -> str | None:
        item = kpis.get(key, {})
        return None if item.get("restricted") or item.get("value") is None else item["value"]

    sentences = [f"From {_day(citation.period_start)} to {_day(last)}, for {scope}:"]
    parts = []
    if (utilization := value("fleet_utilization")) is not None:
        parts.append(f"utilization was {_number(utilization, 1)}%")
    if (fuel := value("fuel_consumption")) is not None:
        fuel_text = f"fuel burned was {_number(fuel, 0)} m3"
        if (co2 := value("co2_emissions")) is not None:
            fuel_text += f" (about {_number(co2, 0)} t CO2, estimated)"
        parts.append(fuel_text)
    if parts:
        sentences.append("; ".join(parts) + ".")
    if (cost := value("total_operating_cost")) is not None:
        cost_text = f"Operating cost was {_money(cost)}"
        if (variance := value("budget_variance")) is not None:
            figure = Decimal(variance)
            side = "over" if figure > 0 else "under" if figure < 0 else "on"
            cost_text += f", {_number(str(abs(figure)), 2)}% {side} budget"
        sentences.append(cost_text + ".")
    else:
        sentences.append("Cost figures are not available to your role.")
    reliability = []
    if (mtbf := value("mtbf")) is not None:
        reliability.append(f"MTBF was {_number(mtbf, 1)} h")
    if (mttr := value("mttr")) is not None:
        reliability.append(f"MTTR {_number(mttr, 1)} h")
    if (compliance := value("maintenance_compliance")) is not None:
        reliability.append(f"maintenance compliance {_number(compliance, 1)}%")
    if reliability:
        sentences.append(", ".join(reliability) + ".")
    overdue = result.data.get("overdue_orders_at_period_end")
    if overdue is not None:
        sentences.append(f"{overdue} maintenance orders were overdue at the end of the period.")
    return " ".join(sentences)


def _prompt(model: str) -> str:
    prompt = (
        "Write an executive summary of these KPIs of a SIMULATED offshore fleet in two or three "
        "short English sentences. Use only the figures given, copied or rounded; say the period. "
        "If a value is restricted or null, leave it out. Give no advice and take no decisions."
    )
    return prompt + (" /no_think" if _thinks(model) else "")


def summarize(
    session: Session,
    user: User,
    arguments: dict[str, Any],
    llm: LlmClient | None,
    *,
    ip: str | None = None,
    agent: str | None = None,
) -> ExecutiveSummary:
    started = time.perf_counter()
    savepoint = session.begin_nested()
    try:
        result = run_tool(session, user, "get_kpis", arguments)
    finally:
        savepoint.rollback()
    template = template_summary(result)
    summary, source, reason, unsupported = template, "template", "no model configured", []

    if llm is not None:
        payload = {"period": result.citation.as_dict(), "kpis": result.data}
        try:
            reply = llm.chat(
                [
                    {"role": "system", "content": _prompt(llm.model)},
                    {"role": "user", "content": json.dumps(payload, separators=(",", ":"))},
                ]
            )
            text = _clean(reply.content)
            unsupported = unsupported_numbers(text, [result.data, result.citation.as_dict()])
            if text and not unsupported:
                summary, source, reason = text, "model", None
            else:
                reason = "the model's text failed the number check" if text else "empty reply"
        except LlmError as error:
            reason = f"the model failed: {error}"

    question = f"executive summary {json.dumps(result.arguments, sort_keys=True)}"
    _audit(session, user, question, ["get_kpis"], f"summary:{source}", ip, agent)
    return ExecutiveSummary(
        summary=summary,
        source=source,
        reason=reason,
        unsupported_numbers=unsupported,
        citation=CitationOut(**result.citation.as_dict()),
        model=llm.model if llm else None,
        seconds=round(time.perf_counter() - started, 2),
    )
