"""Sign-in rules, as pure functions (no database, no web framework), so they are easy to test.

- Account lockout: 5 wrong passwords in a row lock the account for 15 minutes. This protects
  each account even if an attacker changes IP addresses (the per-IP rate limit does not).
- Password rules: length matters more than symbol rules (NIST SP 800-63B), so the rule is a
  minimum length, a maximum length (hashing very long input wastes CPU) and not reusing the
  e-mail name.
"""

from datetime import datetime, timedelta

MAX_FAILED_ATTEMPTS = 5
LOCK_DURATION = timedelta(minutes=15)
MIN_PASSWORD_LENGTH = 12
MAX_PASSWORD_LENGTH = 128


def is_locked(locked_until: datetime | None, now: datetime) -> bool:
    return locked_until is not None and locked_until > now


def after_failed_attempt(failed_count: int, now: datetime) -> tuple[int, datetime | None]:
    """New (failed_count, locked_until) after a wrong password.

    On the last allowed failure the account is locked and the counter starts again, so the
    user gets the full number of attempts once the lock expires.
    """
    count = failed_count + 1
    if count >= MAX_FAILED_ATTEMPTS:
        return 0, now + LOCK_DURATION
    return count, None


def password_problems(password: str, email: str) -> list[str]:
    """Reasons why a new password is not accepted; an empty list means it is fine."""
    problems = []
    if len(password) < MIN_PASSWORD_LENGTH:
        problems.append(f"must have at least {MIN_PASSWORD_LENGTH} characters")
    if len(password) > MAX_PASSWORD_LENGTH:
        problems.append(f"must have at most {MAX_PASSWORD_LENGTH} characters")
    local_part = email.split("@", 1)[0].lower()
    if len(local_part) >= 4 and local_part in password.lower():
        problems.append("must not contain the e-mail name")
    if password and password.strip() != password:
        problems.append("must not start or end with a space")
    return problems


def normalize_email(email: str) -> str:
    """E-mails are compared without case and surrounding spaces (unique index on lower(email))."""
    return email.strip().lower()


def self_change_problem(
    actor_id: int, target_id: int, new_role: str | None, new_active: bool | None
) -> str | None:
    """An administrator may not remove their own access: that could leave nobody able to
    manage users. Returns the reason, or None when the change is allowed."""
    if actor_id != target_id:
        return None
    if new_active is False:
        return "You cannot deactivate your own account"
    if new_role is not None and new_role != "Administrator":
        return "You cannot remove your own Administrator role"
    return None
