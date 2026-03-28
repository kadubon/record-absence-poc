from record_absence_poc.simulate import run_case_family


def test_multistage_disclosure_exports_all_stages_and_hard_excludes_surrogate() -> None:
    outcomes = {outcome.scenario_id: outcome for outcome in run_case_family("disclosure")}
    outcome = outcomes["disclosure_multistage_hard_exclusion"]

    assert len(outcome.manifests) == 3
    stage0, stage1, stage2 = [manifest.payload for manifest in outcome.manifests]

    assert stage0["disclosure_stage_metadata"]["stage_index"] == 0
    assert stage1["disclosure_stage_metadata"]["stage_index"] == 1
    assert stage2["disclosure_stage_metadata"]["stage_index"] == 2
    assert stage2["hard_exclusion_reasons"]["O_SN"]["categories"] == [
        "record_induced_hard_incompatibility"
    ]
    assert stage2["feasibility_diagnostics"]["O_SN"]["hard_excluded"] is True
    assert outcome.actual_preferred == ("O_RN",)
