from record_absence_poc.simulate import run_case_family


def test_coupled_positive_reports_operational_claim() -> None:
    outcomes = {outcome.scenario_id: outcome for outcome in run_case_family("coupled")}
    positive = outcomes["coupled_positive"]
    certificate = positive.local_certificates[0]
    manifest = positive.manifests[0].payload

    assert certificate.margin > 2 * certificate.epsilon_hat
    assert certificate.coupling_breakdown["support_spillover"] == 0.4
    assert certificate.coupling_breakdown["outside_reoptimization"] == 0.3
    assert manifest["final_claim_status"] == "reported_operational"
    key = f"{certificate.block_id}:{certificate.boundary_fiber_id}"
    assert manifest["coupling_budgets"][key]["audit_breakdown"]["support_spillover"] == 0.4
    assert manifest["coupling_budgets"][key]["final_breakdown"]["outside_reoptimization"] == 0.3
    assert positive.actual_preferred == ("O_SN",)
