from __future__ import annotations

from dataclasses import replace
from itertools import combinations

from .extraction import active_default_ids, triggered_bundle_ids
from .feasibility import audited_ontologies, feasible_ontologies
from .issue_state import compute_issue_state
from .licensing import licensed_bundles
from .types import (
    BoundaryState,
    CandidateOntology,
    CaseFile,
    InteractionRule,
    ScenarioSpec,
    ScoreBreakdown,
    StackConfig,
    SupportBundle,
    SupportProtocol,
    ViolationVector,
)


def _bundle_map(case_file: CaseFile) -> dict[str, SupportBundle]:
    return {bundle.id: bundle for bundle in case_file.bundles}


def _powerset_bundles(bundles: tuple[SupportBundle, ...]) -> tuple[tuple[SupportBundle, ...], ...]:
    result = [tuple()]
    for size in range(1, len(bundles) + 1):
        for subset in combinations(bundles, size):
            result.append(tuple(subset))
    return tuple(result)


def _family_order(bundle_family: tuple[SupportBundle, ...]) -> tuple[str, ...]:
    return tuple(sorted(bundle.id for bundle in bundle_family))


def _support_claim_distinct_counts(bundle_family: tuple[SupportBundle, ...]) -> tuple[dict[str, int], dict[str, int]]:
    multiplicity: dict[str, int] = {}
    provenance: dict[str, set[str]] = {}
    for bundle in bundle_family:
        for claim in bundle.support_claims:
            multiplicity[claim] = multiplicity.get(claim, 0) + 1
            provenance.setdefault(claim, set()).add(bundle.provenance_signature)
    distinct = {claim: len(signatures) for claim, signatures in provenance.items()}
    return multiplicity, distinct


def _score_bundle_family(
    bundle_family: tuple[SupportBundle, ...],
    ontology: CandidateOntology,
    case_file: CaseFile,
    protocol: SupportProtocol,
) -> tuple[float, float, float, float, dict[str, float]]:
    label_block = {label_id: label.block_id for label_id, label in case_file.labels.items()}
    weight = 0.0
    support_by_block = {block_id: 0.0 for block_id in case_file.blocks}
    for bundle in bundle_family:
        weight += bundle.weight
        support_by_block[bundle.block_id] += bundle.weight

    multiplicity, distinct = _support_claim_distinct_counts(bundle_family)
    corroboration = 0.0
    redundancy = 0.0
    for claim, count in multiplicity.items():
        distinct_count = distinct.get(claim, 0)
        kappa = protocol.corroboration_coefficients.get(claim, 0.0)
        rho = protocol.redundancy_coefficients.get(claim, protocol.default_redundancy_coefficient)
        corr_delta = kappa * max(0, distinct_count - 1)
        red_delta = rho * max(0, count - distinct_count)
        corroboration += corr_delta
        redundancy += red_delta
        block_id = label_block[claim]
        support_by_block[block_id] += corr_delta - red_delta
    return weight, corroboration, redundancy, weight + corroboration - redundancy, support_by_block


def canonical_grounded_family(
    ontology: CandidateOntology,
    triggered_bundles: tuple[SupportBundle, ...],
    case_file: CaseFile,
    protocol: SupportProtocol,
) -> tuple[SupportBundle, ...]:
    compatible = tuple(
        bundle for bundle in triggered_bundles if bundle.support_claims.issubset(ontology.labels)
    )
    candidates = []
    for family in _powerset_bundles(compatible):
        weight, corroboration, redundancy, net_support, _ = _score_bundle_family(
            family, ontology, case_file, protocol
        )
        candidates.append(
            (
                net_support,
                weight,
                corroboration,
                -redundancy,
                _family_order(family),
                family,
            )
        )
    if not candidates:
        return tuple()
    best_tuple = max(item[:4] for item in candidates)
    top = [item for item in candidates if item[:4] == best_tuple]
    top.sort(key=lambda item: item[4])
    return tuple(sorted(top[0][5], key=lambda bundle: bundle.id))


def _interaction_adjustments(
    ontology: CandidateOntology,
    interactions: tuple[InteractionRule, ...],
) -> dict[str, float]:
    adjustments: dict[str, float] = {}
    for rule in interactions:
        if not rule.if_all_labels.issubset(ontology.labels):
            continue
        if rule.unless_labels.intersection(ontology.labels):
            continue
        adjustments[rule.id] = rule.effect
    return adjustments


def evaluate_stack(
    case_file: CaseFile,
    scenario: ScenarioSpec,
    stack: StackConfig,
    protocol: SupportProtocol,
    *,
    interactions: tuple[InteractionRule, ...] | None = None,
) -> tuple[dict[str, ScoreBreakdown], tuple[str, ...]]:
    active_defaults = active_default_ids(stack, case_file.defaults)
    triggered_ids = triggered_bundle_ids(stack, case_file.bundles, active_defaults)
    triggered = licensed_bundles(triggered_ids, case_file.bundles)
    active_interactions = interactions if interactions is not None else scenario.interactions
    issue_states = {
        ontology.id: compute_issue_state(
            ontology.labels,
            stack.records,
            stack.issue_memory,
            case_file.issues,
            case_file.closure_rules,
            case_file.penalty_envelope,
        )
        for ontology in case_file.candidate_ontologies
    }
    audited = audited_ontologies(
        ontologies=case_file.candidate_ontologies,
        axioms=case_file.axioms,
        soft_requirements=case_file.soft_requirements,
        default_rules=case_file.defaults,
        triggered_bundles=triggered,
        records=stack.records,
        issue_status_map={ontology_id: state.statuses for ontology_id, state in issue_states.items()},
        closure_rules=case_file.closure_rules,
    )
    if not audited:
        return {}, tuple()
    feasible_ids = {
        result.ontology.id
        for result in feasible_ontologies(
            ontologies=case_file.candidate_ontologies,
            axioms=case_file.axioms,
            soft_requirements=case_file.soft_requirements,
            default_rules=case_file.defaults,
            triggered_bundles=triggered,
            records=stack.records,
            issue_status_map={ontology_id: state.statuses for ontology_id, state in issue_states.items()},
            closure_rules=case_file.closure_rules,
        )
    }
    results: dict[str, ScoreBreakdown] = {}

    for feasibility in audited:
        ontology = feasibility.ontology
        vector = feasibility.violation_vector
        family = canonical_grounded_family(ontology, triggered, case_file, protocol)
        weight, corroboration, redundancy, net_support, support_by_block = _score_bundle_family(
            family, ontology, case_file, protocol
        )
        issue_state = issue_states[ontology.id]
        local_block_scores = {block_id: support_by_block.get(block_id, 0.0) for block_id in case_file.blocks}
        label_block = {label_id: label.block_id for label_id, label in case_file.labels.items()}
        for status in issue_state.statuses:
            block_id = label_block[status.label_id]
            local_block_scores[block_id] -= case_file.penalty_envelope.burden_weight * status.burden
        for rule in case_file.closure_rules:
            if rule.label_id in ontology.labels and rule.missing_records.difference(stack.records):
                local_block_scores[label_block[rule.label_id]] -= (
                    case_file.penalty_envelope.closure_weight * rule.burden
                )
        adjustments = _interaction_adjustments(ontology, active_interactions)
        global_score = sum(local_block_scores.values()) + sum(adjustments.values())
        results[ontology.id] = ScoreBreakdown(
            ontology_id=ontology.id,
            stack_id=stack.id,
            feasible=ontology.id in feasible_ids,
            hard_excluded=bool(feasibility.hard_constraints),
            violation_vector=vector,
            hard_constraints=feasibility.hard_constraints,
            derived_constraints=feasibility.derived_constraints,
            contained_labels=tuple(sorted(ontology.labels)),
            canonical_bundle_ids=tuple(bundle.id for bundle in family),
            support_weight=weight,
            corroboration_bonus=corroboration,
            redundancy_penalty=redundancy,
            net_support=net_support,
            issue_burden=issue_state.base_burden,
            closure_burden=issue_state.closure_burden,
            penalty=issue_state.penalty,
            local_block_scores=local_block_scores,
            interaction_adjustments=adjustments,
            global_score=global_score,
            issue_statuses=issue_state.statuses,
        )

    preferred = tuple(
        ontology_id
        for ontology_id, breakdown in sorted(results.items())
        if breakdown.feasible
        and breakdown.global_score == max(item.global_score for item in results.values() if item.feasible)
    )
    return results, preferred


def realized_boundary_state(
    case_file: CaseFile,
    stack: StackConfig,
    scores: dict[str, ScoreBreakdown],
    *,
    ontology_id: str,
    block_id: str,
    interactions: tuple[InteractionRule, ...] = (),
) -> BoundaryState:
    score = scores[ontology_id]
    label_block = {label_id: label.block_id for label_id, label in case_file.labels.items()}
    bundle_map = _bundle_map(case_file)
    active_defaults = active_default_ids(stack, case_file.defaults)
    active_default_ids_for_block = tuple(
        sorted(
            rule.id
            for rule in case_file.defaults
            if rule.id in active_defaults and any(label_block[label] == block_id for label in rule.supports)
        )
    )
    active_bundle_ids = tuple(
        sorted(
            bundle_id
            for bundle_id in score.canonical_bundle_ids
            if bundle_map[bundle_id].block_id == block_id
        )
    )
    supported_labels = tuple(
        sorted(
            {
                label_id
                for bundle_id in active_bundle_ids
                for label_id in bundle_map[bundle_id].support_claims
            }
        )
    )
    outside_bundle_ids = tuple(
        sorted(
            bundle_id
            for bundle_id in score.canonical_bundle_ids
            if bundle_map[bundle_id].block_id != block_id
        )
    )
    outside_labels = tuple(sorted(label for label in score.contained_labels if label_block[label] != block_id))
    unresolved_issue_ids = tuple(
        sorted(
            status.issue_id
            for status in score.issue_statuses
            if status.unresolved and label_block[status.label_id] != block_id
        )
    )
    open_closure_rule_ids = tuple(
        sorted(
            rule.id
            for rule in case_file.closure_rules
            if rule.label_id in score.contained_labels
            and label_block[rule.label_id] != block_id
            and rule.missing_records.difference(stack.records)
        )
    )
    active_interaction_ids = tuple(
        sorted(
            rule.id
            for rule in interactions
            if rule.id in score.interaction_adjustments
            and any(label_block.get(label) == block_id for label in rule.if_all_labels)
            and any(label_block.get(label) != block_id for label in rule.if_all_labels)
        )
    )
    support_conflict = len(supported_labels) > 1
    fiber_parts = [
        f"outside:{','.join(outside_labels) if outside_labels else 'none'}",
        f"issues:{','.join(unresolved_issue_ids) if unresolved_issue_ids else 'clear'}",
        f"closure:{','.join(open_closure_rule_ids) if open_closure_rule_ids else 'clear'}",
        f"conflict:{'yes' if support_conflict else 'no'}",
        f"interactions:{','.join(active_interaction_ids) if active_interaction_ids else 'none'}",
    ]
    summary_parts = [
        f"outside support: {'none' if not outside_bundle_ids and not outside_labels else ', '.join((*outside_bundle_ids, *outside_labels))}",
        f"outside issues: {'clear' if not unresolved_issue_ids else ', '.join(unresolved_issue_ids)}",
        f"outside closure: {'clear' if not open_closure_rule_ids else ', '.join(open_closure_rule_ids)}",
        f"cross-block interactions: {'none' if not active_interaction_ids else ', '.join(active_interaction_ids)}",
        f"support conflict: {'yes' if support_conflict else 'no'}",
    ]
    return BoundaryState(
        block_id=block_id,
        ontology_id=ontology_id,
        active_bundle_ids=active_bundle_ids,
        active_default_ids=active_default_ids_for_block,
        supported_labels=supported_labels,
        outside_bundle_ids=outside_bundle_ids,
        outside_labels=outside_labels,
        unresolved_issue_ids=unresolved_issue_ids,
        open_closure_rule_ids=open_closure_rule_ids,
        active_interaction_ids=active_interaction_ids,
        support_conflict=support_conflict,
        fiber_id="|".join(fiber_parts),
        human_summary="; ".join(summary_parts),
    )


def reevaluate_with_stack(
    previous: dict[str, ScoreBreakdown],
    new_stack_id: str,
) -> dict[str, ScoreBreakdown]:
    return {ontology_id: replace(score, stack_id=new_stack_id) for ontology_id, score in previous.items()}


def local_margin(
    scores: dict[str, ScoreBreakdown],
    ontologies: tuple[CandidateOntology, ...],
    block_id: str,
    target_label: str,
    rival_label: str,
    *,
    same_fiber_ids: frozenset[str] | None = None,
) -> tuple[float, float, float]:
    ontology_map = {ontology.id: ontology for ontology in ontologies}
    target_values = []
    rival_values = []
    for ontology_id, breakdown in scores.items():
        if same_fiber_ids is not None and ontology_id not in same_fiber_ids:
            continue
        labels = ontology_map[ontology_id].labels
        if target_label in labels and rival_label not in labels:
            target_values.append(breakdown.local_block_scores[block_id])
        if rival_label in labels and target_label not in labels:
            rival_values.append(breakdown.local_block_scores[block_id])
    if not target_values or not rival_values:
        raise ValueError(f"Could not compute local margin on block {block_id}")
    target_min = min(target_values)
    rival_max = max(rival_values)
    return target_min, rival_max, target_min - rival_max


def preferred_labels(
    preferred_ids: tuple[str, ...],
    ontologies: tuple[CandidateOntology, ...],
) -> tuple[frozenset[str], ...]:
    ontology_map = {ontology.id: ontology for ontology in ontologies}
    return tuple(ontology_map[item].labels for item in preferred_ids)
