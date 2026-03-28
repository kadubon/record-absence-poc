from pathlib import Path


def test_examples_exist_and_include_expected_fields() -> None:
    base = Path("docs/examples")
    manifest = base / "sample_manifest.json"
    summary = base / "sample_case_summary.csv"
    trajectory = base / "sample_disclosure_trajectory.csv"
    results = base / "sample_results_table.csv"

    assert manifest.is_file()
    assert summary.is_file()
    assert trajectory.is_file()
    assert results.is_file()

    manifest_text = manifest.read_text(encoding="utf-8")
    assert '"hard_exclusion_reasons"' in manifest_text
    assert '"record_induced_hard_incompatibility"' in manifest_text

    summary_text = summary.read_text(encoding="utf-8")
    assert "coupled_negative_control,withheld" in summary_text

    trajectory_text = trajectory.read_text(encoding="utf-8")
    assert "stage_index,stack_id,preferred" in trajectory_text
    assert "True,False,True" in trajectory_text
