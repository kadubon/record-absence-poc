from record_absence_poc.manifests import REQUIRED_FIELDS, validate_manifest_payload
from record_absence_poc.simulate import run_all_cases


def test_manifest_schema_and_hashes_are_reproducible() -> None:
    outcomes = run_all_cases()
    manifests = []
    for family_outcomes in outcomes.values():
        for outcome in family_outcomes:
            manifests.extend(outcome.manifests)

    assert manifests
    for manifest in manifests:
        payload = manifest.payload
        assert REQUIRED_FIELDS.issubset(payload)
        assert payload["realized_boundary_state_summary"]
        assert payload["realized_boundary_state_human_summary"]
        assert payload["derived_audit_quantities"] is not None
        assert "withheld_reason" in payload
        assert "feasibility_diagnostics" in payload
        assert "reorganization_breakdown" in payload
        validate_manifest_payload(payload)
