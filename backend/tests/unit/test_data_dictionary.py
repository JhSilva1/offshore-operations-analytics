"""The committed data dictionary must match the models."""

from app.db.data_dictionary import OUTPUT, render


def test_data_dictionary_is_up_to_date():
    assert OUTPUT.exists(), "Generate it: uv run python -m app.db.data_dictionary"
    committed = OUTPUT.read_text(encoding="utf-8")

    assert committed == render(), (
        "docs/data-dictionary.md is out of date. "
        "Regenerate it from backend/: uv run python -m app.db.data_dictionary"
    )
