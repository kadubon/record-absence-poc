from __future__ import annotations

from .types import CaseFile, ComparisonSpec, ScoreBreakdown


def hard_constraint_category(reason: str) -> str:
    if reason.startswith("axiom:"):
        return "static_axiom_failure"
    if reason.startswith("protocol:"):
        return "static_protocol_constraint"
    if reason.startswith("record:"):
        return "record_induced_hard_incompatibility"
    return "unknown_hard_constraint"


def feasibility_catalog(scores: dict[str, ScoreBreakdown]) -> dict[str, dict[str, object]]:
    return {
        ontology_id: {
            "feasible": score.feasible,
            "hard_excluded": score.hard_excluded,
            "hard_exclusion_reasons": list(score.hard_constraints),
            "hard_exclusion_categories": [hard_constraint_category(reason) for reason in score.hard_constraints],
            "violation_vector": list(score.violation_vector.as_tuple()),
            "derived_constraints": list(score.derived_constraints),
        }
        for ontology_id, score in sorted(scores.items())
    }


def feasibility_changes(
    before_scores: dict[str, ScoreBreakdown],
    after_scores: dict[str, ScoreBreakdown],
) -> list[dict[str, object]]:
    changes: list[dict[str, object]] = []
    for ontology_id in sorted(set(before_scores).union(after_scores)):
        before = before_scores.get(ontology_id)
        after = after_scores.get(ontology_id)
        if before is None or after is None:
            continue
        if (
            before.feasible != after.feasible
            or before.hard_constraints != after.hard_constraints
            or before.violation_vector != after.violation_vector
        ):
            changes.append(
                {
                    "ontology_id": ontology_id,
                    "before_feasible": before.feasible,
                    "after_feasible": after.feasible,
                    "before_hard_constraints": list(before.hard_constraints),
                    "after_hard_constraints": list(after.hard_constraints),
                    "before_violation_vector": list(before.violation_vector.as_tuple()),
                    "after_violation_vector": list(after.violation_vector.as_tuple()),
                }
            )
    return changes


def score_components(case_file: CaseFile, score: ScoreBreakdown) -> dict[str, float]:
    issue_component = -case_file.penalty_envelope.burden_weight * score.issue_burden
    closure_component = -case_file.penalty_envelope.closure_weight * score.closure_burden
    interaction_component = sum(score.interaction_adjustments.values())
    return {
        "support_change_contribution": score.net_support,
        "issue_state_contribution": issue_component,
        "closure_contribution": closure_component,
        "reoptimization_coupling_contribution": interaction_component,
        "total": score.global_score,
    }


def _select_reference_ontology(
    scores: dict[str, ScoreBreakdown],
    *,
    target_label: str,
    rival_label: str,
) -> str | None:
    candidates: list[tuple[float, str]] = []
    for ontology_id, score in scores.items():
        labels = set(score.contained_labels)
        if rival_label.startswith("omit:"):
            if target_label in labels:
                candidates.append((score.global_score, ontology_id))
            continue
        if target_label in labels and rival_label not in labels:
            candidates.append((score.global_score, ontology_id))
    if not candidates:
        return None
    candidates.sort(key=lambda item: (-item[0], item[1]))
    return candidates[0][1]


def _select_rival_ontology(
    scores: dict[str, ScoreBreakdown],
    *,
    target_label: str,
    rival_label: str,
) -> str | None:
    candidates: list[tuple[float, str]] = []
    for ontology_id, score in scores.items():
        labels = set(score.contained_labels)
        if rival_label.startswith("omit:"):
            if target_label not in labels:
                candidates.append((score.global_score, ontology_id))
            continue
        if rival_label in labels and target_label not in labels:
            candidates.append((score.global_score, ontology_id))
    if not candidates:
        return None
    candidates.sort(key=lambda item: (-item[0], item[1]))
    return candidates[0][1]


def gap_breakdown(
    case_file: CaseFile,
    scores: dict[str, ScoreBreakdown],
    comparison: ComparisonSpec,
) -> dict[str, object]:
    target_id = _select_reference_ontology(
        scores,
        target_label=comparison.target_label,
        rival_label=comparison.rival_label,
    )
    rival_id = _select_rival_ontology(
        scores,
        target_label=comparison.target_label,
        rival_label=comparison.rival_label,
    )
    if target_id is None or rival_id is None:
        return {
            "target_reference_ontology": target_id,
            "rival_reference_ontology": rival_id,
            "gap_components": {},
            "hard_feasibility_shift": "comparison_side_missing",
        }
    target_components = score_components(case_file, scores[target_id])
    rival_components = score_components(case_file, scores[rival_id])
    return {
        "target_reference_ontology": target_id,
        "rival_reference_ontology": rival_id,
        "target_components": target_components,
        "rival_components": rival_components,
        "gap_components": {
            key: round(target_components[key] - rival_components[key], 6)
            for key in target_components
        },
        "hard_feasibility_shift": {
            "target_hard_excluded": scores[target_id].hard_excluded,
            "rival_hard_excluded": scores[rival_id].hard_excluded,
        },
    }


def transition_breakdown(
    case_file: CaseFile,
    comparison: ComparisonSpec,
    before_scores: dict[str, ScoreBreakdown],
    after_scores: dict[str, ScoreBreakdown],
    *,
    before_stack_id: str,
    after_stack_id: str,
) -> dict[str, object]:
    before_gap = gap_breakdown(case_file, before_scores, comparison)
    after_gap = gap_breakdown(case_file, after_scores, comparison)
    gap_delta = {}
    if before_gap.get("gap_components") and after_gap.get("gap_components"):
        for key, after_value in after_gap["gap_components"].items():
            before_value = before_gap["gap_components"].get(key, 0.0)
            gap_delta[key] = round(after_value - before_value, 6)
    return {
        "from_stack": before_stack_id,
        "to_stack": after_stack_id,
        "before": before_gap,
        "after": after_gap,
        "gap_delta": gap_delta,
        "feasibility_status_changes": feasibility_changes(before_scores, after_scores),
    }
