from record_absence_poc.simulate import run_case_family


def test_exact_case_reports_zero_coupling_claim() -> None:
    outcome = run_case_family("exact")[0]
    manifest = outcome.manifests[0].payload
    certificate = outcome.local_certificates[0]

    assert certificate.epsilon_hat == 0.0
    assert certificate.margin == 5.0
    assert manifest["final_claim_status"] == "reported_exact"
    assert manifest["realized_boundary_fiber_identifiers"] == [certificate.boundary_fiber_id]
    assert manifest["realized_boundary_state_summary"]
    assert manifest["final_epsilon_hat"][f"{certificate.block_id}:{certificate.boundary_fiber_id}"] == 0.0
    assert outcome.actual_preferred == ("O_SN",)
    assert outcome.baseline_preferred["baseline_complete"] == ("O_RP",)
