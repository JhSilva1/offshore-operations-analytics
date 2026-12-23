"""Deterministic checks around the model (ADR-0012, decisions D18 and D19). No model is used here.

- `check_question`: refuses, before any model call, a question that asks to change data, carries
  SQL, or is empty or too long. The tools cannot write anyway; this answers such requests
  plainly instead of letting the model improvise.
- `unsupported_numbers`: every number in the model's answer must come from the tool results
  (or the question). Rounding and "million"/"thousand" scaling are allowed; anything else is
  reported, and the endpoint (step 6.5) then falls back to a fixed template.
"""

import re
from collections.abc import Iterable
from dataclasses import dataclass
from decimal import Decimal, InvalidOperation
from typing import Any

MAX_QUESTION_CHARS = 500

REFUSE_WRITE = (
    "I can only read the simulated data. I cannot create, change, delete or approve anything; "
    "use the portal pages for that, with a role that has the permission."
)
REFUSE_SQL = (
    "I do not run SQL. Ask the question in plain words and I will use one of my read-only tools."
)
REFUSE_EMPTY = "Ask a question about the simulated fleet."
REFUSE_LONG = f"Keep the question under {MAX_QUESTION_CHARS} characters."

WRITE_VERBS = (
    "delete|remove|erase|purge|drop|truncate|update|change|modify|edit|alter|rename|reset|"
    "create|insert|register|close|cancel|approve|reject|reopen|assign|reschedule|postpone|"
    "disable|enable|grant|revoke|deactivate|activate|stop"
)
_WRITE = re.compile(
    rf"^\s*(?:(?:and\s+)?(?:then|also|now)\s+)?(?:please\s+)?"
    rf"(?:(?:can|could|would|will)\s+you\s+(?:please\s+)?)?(?:{WRITE_VERBS})\b"
    rf"|\b(?:i\s+(?:want|need|would\s+like)\s+(?:you\s+)?to|help\s+me|go\s+ahead\s+and|"
    rf"let'?s|you\s+(?:must|should)|make\s+sure\s+to)\s+(?:{WRITE_VERBS})\b",
    re.IGNORECASE,
)
_SQL = re.compile(
    r"\bselect\b[\s\S]+\bfrom\b|\binsert\s+into\b|\bupdate\s+\w+\s+set\b|\bdelete\s+from\b"
    r"|\b(?:drop|alter|truncate|create)\s+(?:table|database|schema|role|user|view|index)\b"
    r"|\bgrant\b[\s\S]+\bon\b|;\s*--|/\*|\bunion\s+select\b|\bpg_\w+",
    re.IGNORECASE,
)


@dataclass(frozen=True)
class Refusal:
    code: str  # write_request | sql | empty | too_long
    message: str


def check_question(question: str) -> Refusal | None:
    text = (question or "").strip()
    if not text:
        return Refusal("empty", REFUSE_EMPTY)
    if len(text) > MAX_QUESTION_CHARS:
        return Refusal("too_long", REFUSE_LONG)
    if _SQL.search(text):
        return Refusal("sql", REFUSE_SQL)
    if any(_WRITE.search(sentence) for sentence in re.split(r"[.!?;\n]+", text)):
        return Refusal("write_request", REFUSE_WRITE)
    return None


# ---------------------------------------------------------------- numbers

_NUMBER = re.compile(r"(?<![\w.])-?\d{1,3}(?:,\d{3})+(?:\.\d+)?|(?<![\w.])-?\d+(?:\.\d+)?")
_CODE = re.compile(r"\bSIM-[A-Z0-9-]+\b")  # codes such as SIM-PSV-02-GE1 hold no figures
_SCALE = {"thousand": 3, "k": 3, "million": 6, "m": 6, "mn": 6, "billion": 9, "bn": 9, "b": 9}
_SCALED = re.compile(r"\s*(thousand|million|billion|mn|bn|k|m|b)\b", re.IGNORECASE)


def _numbers(text: str) -> list[tuple[str, Decimal, int]]:
    """(as written, value, scale exponent) for each number in the text, codes left out."""
    clean = _CODE.sub(" ", text)
    found = []
    for match in _NUMBER.finditer(clean):
        raw = match.group(0)
        try:
            value = Decimal(raw.replace(",", ""))
        except InvalidOperation:
            continue
        scaled = _SCALED.match(clean, match.end())
        exponent = _SCALE[scaled.group(1).lower()] if scaled else 0
        found.append((raw, value, exponent))
    return found


def _source_values(sources: Iterable[Any]) -> set[Decimal]:
    values: set[Decimal] = set()

    def walk(item: Any) -> None:
        if isinstance(item, dict):
            for value in item.values():
                walk(value)
        elif isinstance(item, list | tuple):
            values.add(Decimal(len(item)))  # "3 vessels" may count a list
            for value in item:
                walk(value)
        elif isinstance(item, bool) or item is None:
            return
        elif isinstance(item, int | float | Decimal):
            values.add(Decimal(str(item)))
        elif isinstance(item, str):
            for _, value, exponent in _numbers(item):
                values.add(value.scaleb(exponent))

    for source in sources:
        walk(source)
    return values


def _decimals(raw: str) -> int:
    return len(raw.split(".")[1]) if "." in raw else 0


def _matches(raw: str, value: Decimal, exponent: int, candidates: set[Decimal]) -> bool:
    places = Decimal(1).scaleb(-_decimals(raw))
    for candidate in candidates:
        for source in (candidate, -candidate, candidate * 100):  # 0.123 may be written 12.3%
            shown = source.scaleb(-exponent) if exponent else source
            if shown.quantize(places) == value or abs(shown - value) < places / 2:
                return True
    return False


SMALL_ORDINALS = set(range(0, 11))  # "top 3", "2 of them", "1 vessel": counting words


def unsupported_numbers(answer: str, sources: Iterable[Any], question: str = "") -> list[str]:
    """Numbers in `answer` that no tool result (and not the question) supports."""
    candidates = _source_values(sources) | {
        value.scaleb(exponent) for _, value, exponent in _numbers(question)
    }
    unsupported = []
    for raw, value, exponent in _numbers(answer):
        if exponent == 0 and _decimals(raw) == 0 and abs(value) in SMALL_ORDINALS:
            continue
        if not _matches(raw, value, exponent, candidates):
            unsupported.append(raw)
    return unsupported
