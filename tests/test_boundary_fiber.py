from record_absence_poc.simulate import run_case_family


def test_realized_boundary_fiber_is_state_derived_and_changes() -> None:
    outcomes = {outcome.scenario_id: outcome for outcome in run_case_family("coupled")}
    positive = outcomes["coupled_positive"].local_certificates[0]
    negative = outcomes["coupled_negative_control"].local_certificates[0]

    assert positive.boundary_fiber_id != negative.boundary_fiber_id
    assert positive.realized_boundary_state.outside_labels == ()
    assert negative.realized_boundary_state.outside_labels == ("personnel_entry",)
    assert positive.realized_boundary_state.fiber_id == positive.boundary_fiber_id
    assert negative.realized_boundary_state.fiber_id == negative.boundary_fiber_id
