from record_absence_poc.frame import load_case_file
from record_absence_poc.issue_state import issue_memory_dict, transition_issue_memory


def test_issue_memory_grows_unresolved_and_resets_on_resolution() -> None:
    case_file = load_case_file("tenure")
    unresolved_records = frozenset({"r_support"})
    resolved_records = frozenset({"r_support", "r_resolve"})

    step_1 = issue_memory_dict(transition_issue_memory(unresolved_records, {}, case_file.issues))
    step_2 = issue_memory_dict(transition_issue_memory(unresolved_records, step_1, case_file.issues))
    resolved = issue_memory_dict(transition_issue_memory(resolved_records, step_2, case_file.issues))

    assert step_1["legacy_item"]["provenance_gap"] == 1
    assert step_2["legacy_item"]["provenance_gap"] == 2
    assert resolved["legacy_item"]["provenance_gap"] == 0
