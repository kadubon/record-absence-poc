from record_absence_poc.simulate import run_case_family


def test_negative_control_is_withheld() -> None:
    outcomes = {outcome.scenario_id: outcome for outcome in run_case_family("coupled")}
    negative = outcomes["coupled_negative_control"]
    certificate = negative.local_certificates[0]
    manifest = negative.manifests[0].payload

    assert certificate.margin <= 2 * certificate.epsilon_hat
    assert manifest["final_claim_status"] == "withheld"
    assert "support_spillover" in manifest["withheld_reason"]
    assert negative.actual_preferred == ("O_RP",)
