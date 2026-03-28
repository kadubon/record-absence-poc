from pathlib import Path


def test_release_docs_do_not_use_machine_specific_absolute_paths() -> None:
    files = [
        Path("README.md"),
        Path("docs/CASES.md"),
        Path("docs/MANIFEST_SCHEMA.md"),
        Path("docs/RESULTS.md"),
        Path("docs/THEORY_TO_CODE.md"),
        Path("docs/LIMITS.md"),
    ]
    for path in files:
        text = path.read_text(encoding="utf-8")
        assert "/C:/" not in text
        assert "C:\\Users\\" not in text


def test_readme_references_expected_docs_and_examples() -> None:
    text = Path("README.md").read_text(encoding="utf-8")
    for relative_path in (
        "docs/RESULTS.md",
        "docs/THEORY_TO_CODE.md",
        "docs/LIMITS.md",
        "docs/CASES.md",
        "docs/MANIFEST_SCHEMA.md",
        "docs/examples/sample_manifest.json",
    ):
        assert relative_path in text
        assert Path(relative_path).exists()
