from record_absence_poc.simulate import run_case_family


def test_tenure_penalty_growth_is_monotone_and_erases() -> None:
    outcome = run_case_family("tenure")[0]
    keep_scores = outcome.auxiliary["keep_scores"]
    baseline_scores = outcome.scoreboards["baseline_resolved"]
    keep_baseline = baseline_scores["KEEP"]

    assert keep_scores == sorted(keep_scores, reverse=True)
    assert outcome.erasure_step == 3
    assert keep_baseline.issue_statuses[0].unresolved is False
    assert keep_baseline.issue_statuses[0].tenure == 0
    assert outcome.manifests[0].payload["final_claim_status"] == "reported_eventual_erasure"
