from __future__ import annotations

from typing import Any

from .frame import frame_payload, stable_hash, support_protocol_payload
from .diagnostics import hard_constraint_category
from .scoring import local_margin, preferred_labels, realized_boundary_state
from .types import (
    BaselineAdmissibility,
    BoundaryState,
    CaseFile,
    CandidateOntology,
    ComparisonSpec,
    CouplingBudget,
    LocalCertificate,
    ScenarioSpec,
    ScoreBreakdown,
    StackConfig,
    SupportProtocol,
    ThresholdFamily,
)


def maximal_baselines(
    baselines: tuple[StackConfig, ...],
    baseline_admissibility: BaselineAdmissibility,
) -> tuple[StackConfig, ...]:
    if not baselines:
        return tuple()
    if baseline_admissibility.selector != "highest_rank":
        raise ValueError(f"Unsupported baseline selector: {baseline_admissibility.selector}")
    max_rank = max(stack.rank for stack in baselines)
    return tuple(stack for stack in baselines if stack.rank == max_rank)


def preferred_all_contain(
    preferred_ids: tuple[str, ...],
    ontologies: tuple[CandidateOntology, ...],
    label_id: str,
) -> bool:
    return all(label_id in labels for labels in preferred_labels(preferred_ids, ontologies))


def preferred_all_omit(
    preferred_ids: tuple[str, ...],
    ontologies: tuple[CandidateOntology, ...],
    label_id: str,
) -> bool:
    return all(label_id not in labels for labels in preferred_labels(preferred_ids, ontologies))


def _configured_cap(
    scenario: ScenarioSpec,
    block_id: str,
) -> CouplingBudget | None:
    by_block = [budget for budget in scenario.coupling_budgets if budget.block_id == block_id]
    if not by_block:
        return None
    return by_block[0]


def _cross_block_interactions(
    case_file: CaseFile,
    scenario: ScenarioSpec,
    block_id: str,
) -> list[tuple[str, float, frozenset[str]]]:
    label_block = {label_id: label.block_id for label_id, label in case_file.labels.items()}
    interactions: list[tuple[str, float, frozenset[str]]] = []
    for rule in scenario.interactions:
        inside = {label for label in rule.if_all_labels if label_block.get(label) == block_id}
        outside = {label for label in rule.if_all_labels if label_block.get(label) != block_id}
        if inside and outside:
            interactions.append((rule.id, rule.effect, frozenset(rule.if_all_labels)))
    return interactions


def _issue_propagation_bound(
    case_file: CaseFile,
    scores: dict[str, ScoreBreakdown],
    block_id: str,
) -> float:
    label_block = {label_id: label.block_id for label_id, label in case_file.labels.items()}
    values = [
        sum(
            status.burden
            for status in breakdown.issue_statuses
            if status.unresolved and label_block.get(status.label_id) != block_id
        )
        for breakdown in scores.values()
    ]
    return 0.0 if not values else max(values) - min(values)


def _closure_spillover_bound(
    case_file: CaseFile,
    scores: dict[str, ScoreBreakdown],
    block_id: str,
) -> float:
    label_block = {label_id: label.block_id for label_id, label in case_file.labels.items()}
    values = []
    for breakdown in scores.values():
        total = 0.0
        contained = set(breakdown.contained_labels)
        for rule in case_file.closure_rules:
            if rule.label_id in contained and label_block.get(rule.label_id) != block_id:
                total += rule.burden
        values.append(total)
    return 0.0 if not values else max(values) - min(values)


def _reoptimization_bound(
    case_file: CaseFile,
    scenario: ScenarioSpec,
    comparison: ComparisonSpec,
) -> float:
    label_block = {label_id: label.block_id for label_id, label in case_file.labels.items()}
    candidate_effects: list[float] = []
    for ontology in case_file.candidate_ontologies:
        if comparison.target_label not in ontology.labels and comparison.rival_label not in ontology.labels:
            continue
        total = 0.0
        for rule in scenario.interactions:
            if not rule.if_all_labels.issubset(ontology.labels):
                continue
            if rule.unless_labels.intersection(ontology.labels):
                continue
            inside = {label for label in rule.if_all_labels if label_block.get(label) == comparison.block_id}
            outside = {label for label in rule.if_all_labels if label_block.get(label) != comparison.block_id}
            if inside and outside:
                total += abs(rule.effect)
        candidate_effects.append(total)
    return 0.0 if not candidate_effects else max(candidate_effects)


def audit_coupling_budget(
    *,
    case_file: CaseFile,
    scenario: ScenarioSpec,
    comparison: ComparisonSpec,
    boundary_state: BoundaryState,
    scores: dict[str, ScoreBreakdown],
) -> CouplingBudget:
    cap = _configured_cap(scenario, comparison.block_id)
    cross_block = _cross_block_interactions(case_file, scenario, comparison.block_id)
    target_interactions = [
        abs(effect)
        for _, effect, labels in cross_block
        if comparison.target_label in labels
    ]
    rival_interactions = [
        abs(effect)
        for _, effect, labels in cross_block
        if comparison.rival_label in labels
    ]
    audit_delta_sup = max(target_interactions, default=0.0)
    audit_delta_iss = _issue_propagation_bound(case_file, scores, comparison.block_id)
    audit_delta_cl = _closure_spillover_bound(case_file, scores, comparison.block_id)
    audit_delta_reopt = max(max(rival_interactions, default=0.0), _reoptimization_bound(case_file, scenario, comparison))
    return CouplingBudget(
        block_id=comparison.block_id,
        boundary_fiber_id=boundary_state.fiber_id,
        audit_delta_sup=audit_delta_sup,
        audit_delta_iss=audit_delta_iss,
        audit_delta_cl=audit_delta_cl,
        audit_delta_reopt=audit_delta_reopt,
        cap_sup=None if cap is None else cap.cap_sup,
        cap_iss=None if cap is None else cap.cap_iss,
        cap_cl=None if cap is None else cap.cap_cl,
        cap_reopt=None if cap is None else cap.cap_reopt,
    )


def _preferred_ids(scores: dict[str, ScoreBreakdown]) -> tuple[str, ...]:
    if not scores:
        return tuple()
    best = max(breakdown.global_score for breakdown in scores.values())
    return tuple(sorted(ontology_id for ontology_id, breakdown in scores.items() if breakdown.global_score == best))


def _witness_ontology_id(
    scores: dict[str, ScoreBreakdown],
    ontologies: tuple[CandidateOntology, ...],
    comparison: ComparisonSpec,
) -> str:
    ontology_map = {ontology.id: ontology for ontology in ontologies}
    preferred_ids = _preferred_ids(scores)
    target_first = [
        ontology_id
        for ontology_id in preferred_ids
        if comparison.target_label in ontology_map[ontology_id].labels
        and comparison.rival_label not in ontology_map[ontology_id].labels
    ]
    if target_first:
        return target_first[0]
    rival_first = [
        ontology_id
        for ontology_id in preferred_ids
        if comparison.rival_label in ontology_map[ontology_id].labels
        and comparison.target_label not in ontology_map[ontology_id].labels
    ]
    if rival_first:
        return rival_first[0]
    if preferred_ids:
        return preferred_ids[0]
    raise ValueError("Could not determine witness ontology")


def _same_fiber_ids(
    case_file: CaseFile,
    stack: StackConfig,
    scores: dict[str, ScoreBreakdown],
    comparison: ComparisonSpec,
    witness_state: BoundaryState,
) -> frozenset[str]:
    return frozenset(
        ontology_id
        for ontology_id in scores
        if realized_boundary_state(
            case_file,
            stack,
            scores,
            ontology_id=ontology_id,
            block_id=comparison.block_id,
        ).fiber_id
        == witness_state.fiber_id
    )


def local_certificate(
    case_file: CaseFile,
    scenario: ScenarioSpec,
    stack: StackConfig,
    comparison: ComparisonSpec,
    scores: dict[str, ScoreBreakdown],
    threshold: ThresholdFamily,
) -> LocalCertificate:
    witness_id = _witness_ontology_id(scores, case_file.candidate_ontologies, comparison)
    boundary_state = realized_boundary_state(
        case_file,
        stack,
        scores,
        ontology_id=witness_id,
        block_id=comparison.block_id,
        interactions=scenario.interactions,
    )
    same_fiber_ids = _same_fiber_ids(case_file, stack, scores, comparison, boundary_state)
    try:
        target_min, rival_max, margin = local_margin(
            scores,
            case_file.candidate_ontologies,
            comparison.block_id,
            comparison.target_label,
            comparison.rival_label,
            same_fiber_ids=same_fiber_ids,
        )
    except ValueError:
        target_min, rival_max, margin = local_margin(
            scores,
            case_file.candidate_ontologies,
            comparison.block_id,
            comparison.target_label,
            comparison.rival_label,
        )
    budget = audit_coupling_budget(
        case_file=case_file,
        scenario=scenario,
        comparison=comparison,
        boundary_state=boundary_state,
        scores=scores,
    )
    epsilon_hat = budget.epsilon_hat
    dominant_component_name, dominant_component_value = max(
        budget.realized_breakdown().items(),
        key=lambda item: item[1],
    )
    if threshold.exact_requires_zero_coupling:
        claim_status = "reported_exact" if epsilon_hat == 0.0 else "withheld"
        withheld_reason = (
            None
            if claim_status != "withheld"
            else f"exact claim requires zero coupling, but epsilon_hat={epsilon_hat:.3f}"
        )
    else:
        claim_status = "reported_operational" if margin > threshold.margin_multiplier * epsilon_hat else "withheld"
        withheld_reason = (
            None
            if claim_status != "withheld"
            else (
                f"margin {margin:.3f} <= {threshold.margin_multiplier:.1f} * epsilon_hat {epsilon_hat:.3f}; "
                f"dominant budget component is {dominant_component_name}={dominant_component_value:.3f}"
            )
        )
    return LocalCertificate(
        block_id=comparison.block_id,
        boundary_fiber_id=boundary_state.fiber_id,
        realized_boundary_state=boundary_state,
        target_label=comparison.target_label,
        rival_label=comparison.rival_label,
        target_min_local_score=target_min,
        rival_max_local_score=rival_max,
        margin=margin,
        epsilon_hat=epsilon_hat,
        audit_epsilon_hat=budget.audit_epsilon_hat,
        exact_zero_coupling=epsilon_hat == 0.0,
        coupling_breakdown=budget.realized_breakdown(),
        audit_breakdown=budget.audit_breakdown(),
        coupling_caps=budget.cap_breakdown(),
        withheld_reason=withheld_reason,
        claim_status=claim_status,
    )


def witness_signature_id(
    case_file: CaseFile,
    scenario: ScenarioSpec,
    baseline_stack: StackConfig,
    scores: dict[str, ScoreBreakdown],
) -> str:
    payload: dict[str, Any] = {
        "family_id": case_file.family_id,
        "scenario_id": scenario.id,
        "baseline_stack_id": baseline_stack.id,
        "feasible_ontologies": sorted(scores),
        "local_block_scores": {
            ontology_id: breakdown.local_block_scores for ontology_id, breakdown in sorted(scores.items())
        },
        "derived_constraints": {
            ontology_id: list(breakdown.derived_constraints) for ontology_id, breakdown in sorted(scores.items())
        },
    }
    if scenario.comparison is not None:
        payload["comparison"] = {
            "block_id": scenario.comparison.block_id,
            "target_label": scenario.comparison.target_label,
            "rival_label": scenario.comparison.rival_label,
        }
    return f"sig-{stable_hash(payload)[:12]}"


def build_manifest_payload(
    *,
    case_file: CaseFile,
    scenario: ScenarioSpec,
    theorem_name: str,
    case_id: str,
    threshold: ThresholdFamily | None,
    support_protocol: SupportProtocol,
    baseline_admissibility: BaselineAdmissibility,
    claim_status: str,
    witness_signature_ids: list[str],
    local_certificates: list[LocalCertificate],
    observed_quantities: list[dict[str, Any]],
    derived_audit_quantities: list[dict[str, Any]],
    conservative_envelopes: list[dict[str, Any]],
    analyst_parameters: list[dict[str, Any]],
    reorganization_breakdown: dict[str, Any] | None = None,
    feasibility_diagnostics: dict[str, Any] | None = None,
    feasibility_status_changes: list[dict[str, Any]] | None = None,
    disclosure_stage_metadata: dict[str, Any] | None = None,
    disclosure_ids: list[str] | None = None,
    withheld_reason: str | None = None,
    notes: str = "",
) -> dict[str, Any]:
    frame_hash = stable_hash(frame_payload(case_file))
    protocol_hash = stable_hash(support_protocol_payload(case_file, support_protocol))
    coupling_payload = {
        f"{certificate.block_id}:{certificate.boundary_fiber_id}": {
            "final_breakdown": certificate.coupling_breakdown,
            "audit_breakdown": certificate.audit_breakdown,
            "caps": certificate.coupling_caps,
            "epsilon_hat": certificate.epsilon_hat,
            "audit_epsilon_hat": certificate.audit_epsilon_hat,
        }
        for certificate in local_certificates
    }
    local_margin_payload = {
        f"{certificate.block_id}:{certificate.boundary_fiber_id}": {
            "target_label": certificate.target_label,
            "rival_label": certificate.rival_label,
            "target_min_local_score": certificate.target_min_local_score,
            "rival_max_local_score": certificate.rival_max_local_score,
            "margin": certificate.margin,
        }
        for certificate in local_certificates
    }
    boundary_payload = {
        f"{certificate.block_id}:{certificate.boundary_fiber_id}": certificate.realized_boundary_state.summary()
        for certificate in local_certificates
    }
    hard_exclusion_reasons = {
        ontology_id: {
            "categories": list(score.get("hard_exclusion_categories", [])),
            "reasons": list(score.get("hard_exclusion_reasons", [])),
        }
        for ontology_id, score in (feasibility_diagnostics or {}).items()
        if score.get("hard_excluded")
    } if feasibility_diagnostics else {}
    payload = {
        "manifest_version": 3,
        "frame_identifier": case_file.frame_id,
        "frame_hash": frame_hash,
        "theorem_demo_name": theorem_name,
        "case_id": case_id,
        "block_catalogue": {
            block_id: {
                "anchors": list(block.anchors),
                "declared_boundary_fibers": list(block.boundary_fibers),
                "boundary_feature_order": list(block.boundary_feature_order),
                "theorem_relevant_labels": list(block.theorem_relevant_labels),
            }
            for block_id, block in sorted(case_file.blocks.items())
        },
        "theorem_relevant_label_families": (
            [list(family) for family in scenario.comparison.theorem_relevant_label_families]
            if scenario.comparison is not None
            else []
        ),
        "threshold_family": threshold.id if threshold is not None else None,
        "support_protocol_identifier": support_protocol.id,
        "support_protocol_hash": protocol_hash,
        "baseline_admissibility_specification": {
            "id": baseline_admissibility.id,
            "selector": baseline_admissibility.selector,
            "rank_field": baseline_admissibility.rank_field,
            "description": baseline_admissibility.description,
        },
        "witness_signature_identifiers": witness_signature_ids,
        "realized_boundary_state_summary": boundary_payload,
        "realized_boundary_state_human_summary": {
            key: value["human_summary"] for key, value in boundary_payload.items()
        },
        "realized_boundary_fiber_identifiers": sorted(certificate.boundary_fiber_id for certificate in local_certificates),
        "local_margins": local_margin_payload,
        "coupling_budgets": coupling_payload,
        "final_epsilon_hat": {
            f"{certificate.block_id}:{certificate.boundary_fiber_id}": certificate.epsilon_hat
            for certificate in local_certificates
        },
        "withheld_reason": withheld_reason,
        "feasibility_diagnostics": feasibility_diagnostics or {},
        "feasibility_status_changes": feasibility_status_changes or [],
        "hard_exclusion_reasons": hard_exclusion_reasons,
        "reorganization_breakdown": reorganization_breakdown or {},
        "disclosure_stage_metadata": disclosure_stage_metadata or {},
        "disclosure_identifiers": disclosure_ids or [],
        "final_claim_status": claim_status,
        "observed_quantities": observed_quantities,
        "derived_audit_quantities": derived_audit_quantities,
        "conservative_envelopes": conservative_envelopes,
        "analyst_chosen_parameters": analyst_parameters,
        "notes": notes,
    }
    payload["manifest_hash"] = stable_hash(payload)
    return payload
