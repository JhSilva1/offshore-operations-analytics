"""Pure sign-in rules: lockout and password policy."""

from datetime import UTC, datetime, timedelta

import pytest

from app.domain.auth import (
    LOCK_DURATION,
    MAX_FAILED_ATTEMPTS,
    after_failed_attempt,
    is_locked,
    normalize_email,
    password_problems,
    self_change_problem,
)

NOW = datetime(2026, 12, 16, 12, 0, tzinfo=UTC)


def test_failures_below_the_limit_only_count() -> None:
    assert after_failed_attempt(0, NOW) == (1, None)
    assert after_failed_attempt(MAX_FAILED_ATTEMPTS - 2, NOW) == (MAX_FAILED_ATTEMPTS - 1, None)


def test_last_allowed_failure_locks_and_resets_the_counter() -> None:
    assert after_failed_attempt(MAX_FAILED_ATTEMPTS - 1, NOW) == (0, NOW + LOCK_DURATION)


def test_lock_lasts_until_its_end_time() -> None:
    until = NOW + LOCK_DURATION
    assert is_locked(until, NOW)
    assert is_locked(until, until - timedelta(seconds=1))
    assert not is_locked(until, until)
    assert not is_locked(None, NOW)


@pytest.mark.parametrize(
    ("password", "expected"),
    [
        ("correct horse battery", []),
        ("short", ["must have at least 12 characters"]),
        ("x" * 129, ["must have at most 128 characters"]),
        ("my-anasouza-2026", ["must not contain the e-mail name"]),
        (" leading space ok?", ["must not start or end with a space"]),
    ],
)
def test_password_rules(password: str, expected: list[str]) -> None:
    assert password_problems(password, "anasouza@example.com") == expected


def test_short_email_names_are_not_checked_inside_the_password() -> None:
    assert password_problems("ana-long-password", "ana@example.com") == []


def test_email_is_compared_without_case_and_spaces() -> None:
    assert normalize_email("  Ana.Souza@Example.COM ") == "ana.souza@example.com"


def test_administrator_cannot_remove_own_access() -> None:
    assert self_change_problem(1, 1, None, False) == "You cannot deactivate your own account"
    assert (
        self_change_problem(1, 1, "Viewer", None) == "You cannot remove your own Administrator role"
    )
    assert self_change_problem(1, 1, "Administrator", True) is None
    assert self_change_problem(1, 2, "Viewer", False) is None  # changing someone else is fine


def test_api_db_password_command_refuses_a_missing_password(monkeypatch, capsys) -> None:
    from types import SimpleNamespace

    import app.cli as cli

    monkeypatch.setattr(cli, "get_settings", lambda: SimpleNamespace(postgres_api_password=None))
    assert cli.main(["set-api-db-password"]) == 1
    assert "POSTGRES_API_PASSWORD" in capsys.readouterr().err


def test_readonly_db_password_command_refuses_a_placeholder(monkeypatch, capsys) -> None:
    from types import SimpleNamespace

    from pydantic import SecretStr

    import app.cli as cli

    settings = SimpleNamespace(postgres_readonly_password=SecretStr("change-me-change-me"))
    monkeypatch.setattr(cli, "get_settings", lambda: settings)
    assert cli.main(["set-readonly-db-password"]) == 1
    assert "POSTGRES_READONLY_PASSWORD" in capsys.readouterr().err
