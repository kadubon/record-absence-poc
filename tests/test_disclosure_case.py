from record_absence_poc.simulate import run_case_family


def test_disclosure_reverses_preference() -> None:
    outcome = run_case_family("disclosure")[0]
    before_manifest, after_manifest = outcome.manifests
    before_scores = outcome.scoreboards["actual_pre_disclosure"]
    after_scores = outcome.scoreboards["actual_pre_disclosure+routine_memo_disclosed"]

    assert outcome.auxiliary["before_preferred"] == ("O_SN",)
    assert outcome.actual_preferred == ("O_RN",)
    assert outcome.disclosure_audit is not None
    assert "d_sub_redaction" in outcome.disclosure_audit.defeated_defaults
    assert "b2" in outcome.disclosure_audit.removed_bundles
    assert "b3" in outcome.disclosure_audit.added_bundles
    assert before_scores["O_SN"].feasible is True
    assert after_scores["O_SN"].feasible is False
    assert after_scores["O_SN"].violation_vector.default == 1
    assert "derived:residual_support_below_floor:surrogate_subproject" in after_scores["O_SN"].derived_constraints
    assert before_manifest.payload["final_claim_status"] == "reported_exact"
    assert after_manifest.payload["final_claim_status"] == "reported_exact_after_disclosure"
