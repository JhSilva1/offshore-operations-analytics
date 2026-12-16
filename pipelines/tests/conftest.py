import csv
from pathlib import Path

import pytest

from ooad_pipelines.generate import build_tables, generate
from ooad_pipelines.generators.config import GeneratorConfig


@pytest.fixture(scope="session")
def config() -> GeneratorConfig:
    return GeneratorConfig(seed=42, inject_quality_issues=False)


@pytest.fixture(scope="session")
def tables(config: GeneratorConfig) -> dict[str, list[dict]]:
    """Clean simulated tables as Python values (no planted data problems)."""
    result, _ = build_tables(config)
    return result


@pytest.fixture(scope="session")
def facts(config: GeneratorConfig) -> dict:
    _, result = build_tables(config)
    return result


@pytest.fixture(scope="session")
def generated_dir(tmp_path_factory: pytest.TempPathFactory) -> Path:
    """Files exactly as the CLI writes them, with planted data problems."""
    folder = tmp_path_factory.mktemp("raw")
    generate(GeneratorConfig(seed=42), folder)
    return folder


@pytest.fixture(scope="session")
def clean_dir(tmp_path_factory: pytest.TempPathFactory) -> Path:
    """Files written with --clean: no planted data problems."""
    folder = tmp_path_factory.mktemp("raw_clean")
    generate(GeneratorConfig(seed=42, inject_quality_issues=False), folder)
    return folder


def read_csv(path: Path) -> list[dict[str, str]]:
    with path.open(encoding="utf-8", newline="") as handle:
        return list(csv.DictReader(handle))
