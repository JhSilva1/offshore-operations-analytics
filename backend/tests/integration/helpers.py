"""Shared helpers for integration tests.

Locally, integration tests are skipped when PostgreSQL is not running.
In CI the database must be there, so the workflow sets REQUIRE_DATABASE=1 and a missing
database becomes a test failure instead of a silent skip.
"""

import os

import pytest


def database_unavailable(reason: str) -> None:
    if os.environ.get("REQUIRE_DATABASE") == "1":
        pytest.fail(f"{reason} (REQUIRE_DATABASE=1, so this is an error in CI)")
    pytest.skip(reason)
