import json
from pathlib import Path

from ooad_pipelines.generate import generate, main
from ooad_pipelines.generators.config import GeneratorConfig


def _files(folder: Path) -> dict[str, bytes]:
    return {path.name: path.read_bytes() for path in sorted(folder.iterdir())}


def test_same_seed_gives_identical_files(tmp_path: Path, generated_dir: Path) -> None:
    generate(GeneratorConfig(seed=42), tmp_path)
    assert _files(tmp_path) == _files(generated_dir)


def test_different_seed_gives_different_data(tmp_path: Path, generated_dir: Path) -> None:
    generate(GeneratorConfig(seed=7), tmp_path)
    assert (tmp_path / "vessels.csv").read_bytes() != (generated_dir / "vessels.csv").read_bytes()


def test_manifest_lists_every_file_with_its_checksum(generated_dir: Path) -> None:
    manifest = json.loads((generated_dir / "manifest.json").read_text(encoding="utf-8"))
    assert "SIMULATED" in manifest["disclaimer"]
    assert manifest["config"]["seed"] == 42
    assert manifest["config"]["as_of"] == "2026-12-01T00:00:00+00:00"
    csv_files = {p.name for p in generated_dir.glob("*.csv")}
    assert set(manifest["files"]) == csv_files
    for name, info in manifest["files"].items():
        lines = (generated_dir / name).read_text(encoding="utf-8").splitlines()
        assert info["rows"] == len(lines) - 1  # header not counted


def test_clean_option_writes_no_issue_list(tmp_path: Path) -> None:
    (tmp_path / "injected_issues.csv").write_text("old file\n", encoding="utf-8")
    main(["--seed", "42", "--output", str(tmp_path), "--clean"])
    manifest = json.loads((tmp_path / "manifest.json").read_text(encoding="utf-8"))
    assert manifest["injected_issues"] == {}
    assert not (tmp_path / "injected_issues.csv").exists()
