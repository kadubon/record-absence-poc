from __future__ import annotations

from dataclasses import dataclass

from .types import CandidateOntology, ClosureRule, DefaultRule, IssueStatus, SoftRequirement, SupportBundle, ViolationVector


@dataclass(frozen=True)
class FeasibilityResult:
    ontology: CandidateOntology
    violation_vector: ViolationVector
    hard_constraints: tuple[str, ...]
    derived_constraints: tuple[str, ...]


def respects_axioms(labels: frozenset[str], axioms: dict) -> bool:
    for pair in axioms.get("mutually_exclusive", []):
        if len(pair) != 2:
            continue
        left, right = pair
        if left in labels and right in labels:
            return False
    return True


def _triggered_support_counts(
    ontology: CandidateOntology,
    triggered_bundles: tuple[SupportBundle, ...],
) -> dict[str, int]:
    counts: dict[str, int] = {}
    for bundle in triggered_bundles:
        for claim in bundle.support_claims:
            if claim in ontology.labels:
                counts[claim] = counts.get(claim, 0) + 1
    return counts


def _support_floor(
    label_id: str,
    records: frozenset[str],
    default_rules: tuple[DefaultRule, ...],
) -> tuple[int, bool]:
    defeated_support = any(
        label_id in rule.supports and bool(rule.defeated_by_records.intersection(records))
        for rule in default_rules
    )
    return (2 if defeated_support else 1), defeated_support


def hard_constraints(
    ontology: CandidateOntology,
    *,
    records: frozenset[str],
    default_rules: tuple[DefaultRule, ...],
    triggered_bundles: tuple[SupportBundle, ...],
    axioms: dict,
) -> tuple[str, ...]:
    constraints: list[str] = []
    if not respects_axioms(ontology.labels, axioms):
        constraints.append("axiom:mutually_exclusive")
    for item in axioms.get("protocol_forbidden_combinations", []):
        forbidden = frozenset(item.get("labels", []))
        if forbidden and forbidden.issubset(ontology.labels):
            constraints.append(
                f"protocol:{item.get('id', 'forbidden_combination')}:{item.get('reason', 'protocol_forbidden_combination')}"
            )
    for item in axioms.get("record_induced_exclusions", []):
        trigger_records = frozenset(item.get("trigger_records", []))
        forbidden_labels = frozenset(item.get("forbidden_labels", []))
        if trigger_records and not trigger_records.issubset(records):
            continue
        if forbidden_labels and forbidden_labels.intersection(ontology.labels):
            constraints.append(
                f"record:{item.get('id', 'record_induced_exclusion')}:{item.get('reason', 'record_induced_exclusion')}"
            )
    return tuple(constraints)


def violation_vector(
    ontology: CandidateOntology,
    *,
    soft_requirements: tuple[SoftRequirement, ...],
    default_rules: tuple[DefaultRule, ...],
    issue_statuses: tuple[IssueStatus, ...],
    closure_rules: tuple[ClosureRule, ...],
    records: frozenset[str],
    triggered_bundles: tuple[SupportBundle, ...],
) -> tuple[ViolationVector, tuple[str, ...]]:
    prov = access = default = fit = 0
    derived: list[str] = []
    supported_labels = {
        claim
        for bundle in triggered_bundles
        for claim in bundle.support_claims
        if claim in ontology.labels
    }
    for requirement in soft_requirements:
        violated = False
        if requirement.required_labels and not requirement.required_labels.issubset(ontology.labels):
            violated = True
        if requirement.forbidden_labels.intersection(ontology.labels):
            violated = True
        if not violated:
            continue
        if requirement.kind == "prov":
            prov += requirement.weight
        elif requirement.kind == "access":
            access += requirement.weight
        elif requirement.kind == "def":
            default += requirement.weight
        elif requirement.kind == "fit":
            fit += requirement.weight

    for status in issue_statuses:
        if not status.unresolved:
            continue
        derived.append(f"derived:unresolved_issue:{status.issue_id}")

    for rule in closure_rules:
        if rule.label_id in ontology.labels and rule.missing_records.difference(records):
            derived.append(f"derived:closure_open:{rule.id}")

    support_counts = _triggered_support_counts(ontology, triggered_bundles)
    for label_id in sorted(ontology.labels):
        floor, defeated_support = _support_floor(label_id, records, default_rules)
        if defeated_support and support_counts.get(label_id, 0) < floor:
            default += 1
            derived.append(f"derived:residual_support_below_floor:{label_id}")
        if label_id not in supported_labels:
            derived.append(f"derived:unsupported_fit:{label_id}")

    return ViolationVector(prov=prov, access=access, default=default, fit=fit), tuple(derived)


def audited_ontologies(
    *,
    ontologies: tuple[CandidateOntology, ...],
    axioms: dict,
    soft_requirements: tuple[SoftRequirement, ...],
    default_rules: tuple[DefaultRule, ...],
    triggered_bundles: tuple[SupportBundle, ...],
    records: frozenset[str],
    issue_status_map: dict[str, tuple[IssueStatus, ...]],
    closure_rules: tuple[ClosureRule, ...],
) -> tuple[FeasibilityResult, ...]:
    candidates: list[FeasibilityResult] = []
    for ontology in ontologies:
        hard = hard_constraints(
            ontology,
            records=records,
            default_rules=default_rules,
            triggered_bundles=triggered_bundles,
            axioms=axioms,
        )
        vector, derived = violation_vector(
            ontology,
            soft_requirements=soft_requirements,
            default_rules=default_rules,
            issue_statuses=issue_status_map.get(ontology.id, ()),
            closure_rules=closure_rules,
            records=records,
            triggered_bundles=triggered_bundles,
        )
        candidates.append(
            FeasibilityResult(
                ontology=ontology,
                violation_vector=vector,
                hard_constraints=hard,
                derived_constraints=derived,
            )
        )
    return tuple(candidates)


def feasible_ontologies(
    *,
    ontologies: tuple[CandidateOntology, ...],
    axioms: dict,
    soft_requirements: tuple[SoftRequirement, ...],
    default_rules: tuple[DefaultRule, ...],
    triggered_bundles: tuple[SupportBundle, ...],
    records: frozenset[str],
    issue_status_map: dict[str, tuple[IssueStatus, ...]],
    closure_rules: tuple[ClosureRule, ...],
) -> tuple[FeasibilityResult, ...]:
    candidates = audited_ontologies(
        ontologies=ontologies,
        axioms=axioms,
        soft_requirements=soft_requirements,
        default_rules=default_rules,
        triggered_bundles=triggered_bundles,
        records=records,
        issue_status_map=issue_status_map,
        closure_rules=closure_rules,
    )
    if not candidates:
        return ()
    unconstrained = tuple(result for result in candidates if not result.hard_constraints)
    if not unconstrained:
        return ()
    best = min(result.violation_vector.as_tuple() for result in unconstrained)
    return tuple(result for result in unconstrained if result.violation_vector.as_tuple() == best)
