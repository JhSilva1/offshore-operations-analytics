"""Answer one question with the model, the read-only tools and the guardrails (ADR-0012).

1. `check_question` refuses write requests and SQL before the model is called.
2. The model sees only the tools the user's role may run. It asks for tools; the backend runs
   each call with `run_tool` (checked, READ ONLY, rolled back) and gives the result back. At most
   MAX_ROUNDS rounds and MAX_CALLS_PER_ROUND calls a round.
3. The final text is checked: every number must come from a tool result or the question
   (`unsupported_numbers`). If one does not, or the model used no tool but wrote figures, the
   answer is replaced by a fixed template built from the tool results.
4. The citations come from the tools, never from the model.
5. One AI_QUERY audit row per question: who, the question, the tools called, refused or not,
   template or not. Never the answer text, never tool data.
"""

import json
import re
import time
from datetime import date
from typing import Any

from sqlalchemy.orm import Session

from app.integrations.llm import LlmClient, LlmError, LlmUnavailableError
from app.modules.assistant.guardrails import check_question, unsupported_numbers
from app.modules.assistant.schemas import AssistantAnswer, CitationOut, ToolUse
from app.modules.assistant.tools import (
    ToolRefusedError,
    ToolResult,
    available_tools,
    run_tool,
    today_utc,
)
from app.modules.audit import service as audit
from app.modules.auth.models import User

MAX_ROUNDS = 3
MAX_CALLS_PER_ROUND = 3
_THINK = re.compile(r"<think>[\s\S]*?</think>", re.IGNORECASE)

# The seven sample questions of the phase 6 gate (ROADMAP.md, docs/assistant-acceptance.md).
SAMPLE_QUESTIONS = (
    "What was fleet utilization in March 2026?",
    "Which vessel burned the most fuel from Dec 2025 to Nov 2026?",
    "Which vessels were over budget in Q3 2026?",
    "How many maintenance orders are overdue now, and on which equipment?",
    "What were fleet MTBF and MTTR in the default period?",
    "What anomalies did SIM-PSV-01-ME2 have in the last 30 days?",
    "Compare operating cost of SIM-PSV-02 and SIM-PSV-03 in 2026.",
)

NO_TOOL_ANSWER = (
    "I could not answer that from my read-only tools. I can report the dashboard KPIs, fuel and "
    "cost by vessel, overdue maintenance orders, equipment anomaly flags and the vessel list."
)


class AssistantOffError(Exception):
    """LLM_BASE_URL is empty: the assistant is off."""


def system_prompt(today: date, model: str) -> str:
    prompt = (
        f"You answer questions about a SIMULATED offshore fleet. Today is {today.isoformat()}. "
        "Get every figure from the tools; never guess one. Periods: start inclusive, end "
        "exclusive, so end is the first day AFTER the last month asked (March 2026 = "
        "2026-03-01 to 2026-04-01; Q3 2026 = 2026-07-01 to 2026-10-01; in 2026 = 2026-01-01 "
        "to 2027-01-01; Dec 2025 to Nov 2026 = 2025-12-01 to 2026-12-01). For 'now', "
        "'recent', 'last N days' or no period, leave start and end out: the tools have "
        "defaults. When asked which ones, name every item the tool lists, with the count. "
        "Answer in English in at most three short sentences, copy figures as given or "
        "rounded, and say the period. You can only read data; you take no decisions."
    )
    if _thinks(model):
        prompt += " /no_think"  # qwen3 soft switch: skip the slow thinking phase
    return prompt


def _thinks(model: str) -> bool:
    """Original qwen3 models think before answering; the instruct (2507) ones never do."""
    name = model.lower()
    return name.startswith("qwen3") and "instruct" not in name


def _user_turn(question: str, model: str) -> str:
    # qwen3 reads the /no_think switch most reliably in the user's turn.
    return f"{question} /no_think" if _thinks(model) else question


def _clean(text: str) -> str:
    return _THINK.sub("", text or "").strip()


def _fmt(value: Any) -> str:
    if isinstance(value, str):
        try:
            number = float(value)
        except ValueError:
            return value
        return f"{number:,.2f}".rstrip("0").rstrip(".") if "." in value else f"{int(number):,}"
    return str(value)


def template_answer(results: list[ToolResult]) -> str:
    """A fixed answer built from the tool results only, used when the model's text fails."""
    if not results:
        return NO_TOOL_ANSWER
    lines = ["I could not word a checked answer, so here are the figures the tools returned:"]
    for result in results:
        period = result.citation
        when = (
            f"{period.period_start} to {period.period_end} (end exclusive)"
            if period.period_start
            else f"as of {period.as_of}"
            if period.as_of
            else ""
        )
        facts = []
        for key, value in result.data.items():
            if isinstance(value, dict) and key == "kpis":
                for item in value.values():
                    shown = (
                        "restricted"
                        if item["restricted"]
                        else (f"{_fmt(item['value'])} {item['unit']}")
                    )
                    facts.append(f"{item['label']}: {shown}")
            elif isinstance(value, str | int) and not isinstance(value, bool) and key != "order":
                facts.append(f"{key.replace('_', ' ')}: {_fmt(value)}")
            elif isinstance(value, list) and value and isinstance(value[0], dict):
                first = value[0]
                label = first.get("vessel_code") or first.get("code") or first.get("recorded_at")
                facts.append(f"{len(value)} rows, first {label}")
        lines.append(f"- {result.name} {when}: " + "; ".join(facts[:10]))
    return "\n".join(lines)


def _audit(
    session: Session,
    user: User,
    question: str,
    tools: list[str],
    outcome: str,
    ip: str | None,
    agent: str | None,
) -> None:
    session.rollback()  # leave the read-only transaction of the tools
    audit.record(
        session,
        "AI_QUERY",
        user_id=user.id,
        entity_type="assistant",
        ip_address=ip,
        user_agent=agent,
        changes={"question": question[:500], "tools": tools, "outcome": outcome},
    )
    session.commit()


def _assistant_message(content: str, calls) -> dict[str, Any]:
    return {
        "role": "assistant",
        "content": content or "",
        "tool_calls": [
            {
                "id": call.id,
                "type": "function",
                "function": {"name": call.name, "arguments": json.dumps(call.arguments)},
            }
            for call in calls
        ],
    }


def ask(
    session: Session,
    user: User,
    question: str,
    llm: LlmClient | None,
    *,
    ip: str | None = None,
    agent: str | None = None,
) -> AssistantAnswer:
    started = time.perf_counter()
    question = (question or "").strip()

    refusal = check_question(question)
    if refusal is not None:
        _audit(session, user, question, [], f"refused:{refusal.code}", ip, agent)
        return AssistantAnswer(
            answer=refusal.message,
            refused=True,
            refusal_code=refusal.code,
            seconds=round(time.perf_counter() - started, 2),
        )
    if llm is None:
        raise AssistantOffError("The assistant is off: LLM_BASE_URL is empty.")

    tools = available_tools(user)
    specs = [tool.spec() for tool in tools]
    messages: list[dict[str, Any]] = [
        {"role": "system", "content": system_prompt(today_utc(), llm.model)},
        {"role": "user", "content": _user_turn(question, llm.model)},
    ]
    results: list[ToolResult] = []
    uses: list[ToolUse] = []
    final = ""
    try:
        for round_number in range(MAX_ROUNDS + 1):
            # The last round gets no tools: the model must answer with what it has.
            reply = llm.chat(messages, specs if round_number < MAX_ROUNDS else [])
            calls = reply.tool_calls[:MAX_CALLS_PER_ROUND]
            if not calls:
                final = _clean(reply.content)
                break
            messages.append(_assistant_message(_clean(reply.content), calls))
            for call in calls:
                savepoint = session.begin_nested()
                try:
                    result = run_tool(session, user, call.name, call.arguments)
                    content = result.for_model()
                    results.append(result)
                    uses.append(ToolUse(name=call.name, arguments=result.arguments, ok=True))
                except ToolRefusedError as error:
                    content = json.dumps({"refused": error.code, "message": error.message})
                    uses.append(ToolUse(name=call.name, arguments={}, ok=False, refused=error.code))
                finally:
                    savepoint.rollback()
                messages.append({"role": "tool", "tool_call_id": call.id, "content": content})
    except LlmUnavailableError, LlmError:
        _audit(session, user, question, [u.name for u in uses], "model_error", ip, agent)
        raise

    sources = [result.data for result in results] + [
        result.citation.as_dict() for result in results
    ]
    unsupported = unsupported_numbers(final, sources, question)
    fallback = not final or bool(unsupported)
    answer = template_answer(results) if fallback else final
    outcome = "template" if fallback else "answered"
    _audit(session, user, question, [u.name for u in uses], outcome, ip, agent)

    citations: list[CitationOut] = []
    for result in results:
        citation = CitationOut(**result.citation.as_dict())
        if citation not in citations:
            citations.append(citation)
    return AssistantAnswer(
        answer=answer,
        citations=citations,
        tools=uses,
        fallback=fallback,
        unsupported_numbers=unsupported,
        model=llm.model,
        seconds=round(time.perf_counter() - started, 2),
    )
