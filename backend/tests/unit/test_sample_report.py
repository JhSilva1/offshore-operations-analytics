"""The acceptance report's reference check (app/cli.py `_mentions`): no model, no database."""

import pytest

from app.cli import _mentions


@pytest.mark.parametrize(
    ("answer", "token"),
    [
        ("Fleet utilization in March 2026 was 55.5%.", "55.5"),
        ("Fleet utilization was 55.53%.", "55.53"),
        ("SIM-PSV-02 cost $5,699,278.23.", "5699278.23"),
        ("SIM-PSV-02 cost about $5.7 million.", "5699278.23"),
        ("There are 16 overdue orders.", "16"),
        ("MTBF was 9,410.1 h.", "9410.1"),
        ("SIM-PSV-02 and SIM-PSV-03 were over budget.", "SIM-PSV-03"),
    ],
)
def test_the_reference_is_found(answer, token):
    assert _mentions(answer, token)


@pytest.mark.parametrize(
    ("answer", "token"),
    [
        ("SIM-AHTS-04 burned 4666.563 m3.", "55.5"),  # digits inside another number
        ("Data up to 2026-12-16.", "16"),  # part of a date
        ("The flag was on SIM-PSV-02-GE2.", "SIM-PSV-02"),  # part of an equipment code
        ("Utilization was 61.2%.", "55.5"),
    ],
)
def test_lookalikes_are_not_taken_for_the_reference(answer, token):
    assert not _mentions(answer, token)
