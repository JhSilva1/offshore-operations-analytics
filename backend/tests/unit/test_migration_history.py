"""Checks on the migration files themselves. No database needed."""

from pathlib import Path

from alembic.config import Config
from alembic.script import ScriptDirectory

BACKEND_DIR = Path(__file__).resolve().parents[2]


def _scripts() -> ScriptDirectory:
    return ScriptDirectory.from_config(Config(str(BACKEND_DIR / "alembic.ini")))


def test_migration_history_has_a_single_head():
    # Two heads mean two migrations claim the same parent: the history forked
    # (common after merging two branches) and `upgrade head` becomes ambiguous.
    assert len(_scripts().get_heads()) == 1


def test_every_migration_can_be_downgraded():
    for script in _scripts().walk_revisions():
        source = Path(script.path).read_text(encoding="utf-8")
        assert "def downgrade() -> None:" in source, script.revision
