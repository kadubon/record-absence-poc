from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
from typing import Any


@dataclass(frozen=True)
class RecordToken:
    id: str
    description: str = ""


@dataclass(frozen=True)
class LegacyLabel:
    id: str
    sentence: str
    block_id: str
    description: str = ""


@dataclass(frozen=True)
class Sentence:
    text: str


@dataclass(frozen=True)
class BlockSpec:
    id: str
    anchors: tuple[str, ...]
    boundary_fibers: tuple[str, ...]
    theorem_relevant_labels: tuple[str, ...]
    boundary_feature_order: tuple[str, ...] = (
        "outside_labels",
        "unresolved_issues",
        "open_closure_rules",
        "support_conflict",
    )
    description: str = ""


@dataclass(frozen=True)
class CandidateOntology:
    id: str
    labels: frozenset[str]
    closure_exposure: dict[str, int] = field(default_factory=dict)
    description: str = ""


@dataclass(frozen=True)
class DefaultRule:
    id: str
    trigger_records: frozenset[str]
    supports: frozenset[str]
    defeated_by_records: frozenset[str] = field(default_factory=frozenset)
    description: str = ""


@dataclass(frozen=True)
class LicensedEdge:
    source: str
    target: str
    edge_type: str
    marked: bool = False
    bundle_id: str | None = None
    default_id: str | None = None


@dataclass(frozen=True)
class SupportBundle:
    id: str
    block_id: str
    trigger_records: frozenset[str]
    forbidden_records: frozenset[str]
    support_claims: frozenset[str]
    provenance_signature: str
    issue_effects: frozenset[str]
    weight: float
    required_defaults: frozenset[str]
    edges: tuple[LicensedEdge, ...]
    description: str = ""


@dataclass(frozen=True)
class IssueDefinition:
    id: str
    label_id: str
    trigger_records: frozenset[str]
    resolved_by_records: frozenset[str]
    burden_kind: str
    burden_params: dict[str, float]
    description: str = ""


@dataclass(frozen=True)
class SoftRequirement:
    id: str
    kind: str
    weight: int
    required_labels: frozenset[str] = field(default_factory=frozenset)
    forbidden_labels: frozenset[str] = field(default_factory=frozenset)
    description: str = ""


@dataclass(frozen=True)
class PenaltyEnvelope:
    burden_weight: float
    closure_weight: float


@dataclass(frozen=True)
class InteractionRule:
    id: str
    if_all_labels: frozenset[str]
    unless_labels: frozenset[str]
    effect: float
    description: str = ""


@dataclass(frozen=True)
class ClosureRule:
    id: str
    label_id: str
    missing_records: frozenset[str]
    burden: float
    description: str = ""


@dataclass(frozen=True)
class StackConfig:
    id: str
    records: frozenset[str]
    issue_memory: dict[str, dict[str, int]] = field(default_factory=dict)
    rank: int = 0
    description: str = ""


@dataclass(frozen=True)
class SupportProtocol:
    id: str
    corroboration_coefficients: dict[str, float]
    redundancy_coefficients: dict[str, float]
    default_redundancy_coefficient: float
    tie_break_rule: str
    description: str = ""


@dataclass(frozen=True)
class ThresholdFamily:
    id: str
    margin_multiplier: float
    exact_requires_zero_coupling: bool
    description: str = ""


@dataclass(frozen=True)
class BaselineAdmissibility:
    id: str
    selector: str
    rank_field: str
    description: str = ""


@dataclass(frozen=True)
class ComparisonSpec:
    id: str
    theorem_demo_name: str
    target_label: str
    rival_label: str
    block_id: str
    threshold_family_id: str
    theorem_relevant_label_families: tuple[tuple[str, ...], ...]
    disclosures: tuple[str, ...] = ()


@dataclass(frozen=True)
class CouplingBudget:
    block_id: str
    boundary_fiber_id: str
    audit_delta_sup: float = 0.0
    audit_delta_iss: float = 0.0
    audit_delta_cl: float = 0.0
    audit_delta_reopt: float = 0.0
    cap_sup: float | None = None
    cap_iss: float | None = None
    cap_cl: float | None = None
    cap_reopt: float | None = None

    @staticmethod
    def _clip(value: float, cap: float | None) -> float:
        return min(value, cap) if cap is not None else value

    @property
    def delta_sup(self) -> float:
        return self._clip(self.audit_delta_sup, self.cap_sup)

    @property
    def delta_iss(self) -> float:
        return self._clip(self.audit_delta_iss, self.cap_iss)

    @property
    def delta_cl(self) -> float:
        return self._clip(self.audit_delta_cl, self.cap_cl)

    @property
    def delta_reopt(self) -> float:
        return self._clip(self.audit_delta_reopt, self.cap_reopt)

    @property
    def epsilon_hat(self) -> float:
        return self.delta_sup + self.delta_iss + self.delta_cl + self.delta_reopt

    @property
    def audit_epsilon_hat(self) -> float:
        return self.audit_delta_sup + self.audit_delta_iss + self.audit_delta_cl + self.audit_delta_reopt

    def audit_breakdown(self) -> dict[str, float]:
        return {
            "support_spillover": self.audit_delta_sup,
            "issue_propagation": self.audit_delta_iss,
            "closure_spillover": self.audit_delta_cl,
            "outside_reoptimization": self.audit_delta_reopt,
        }

    def cap_breakdown(self) -> dict[str, float | None]:
        return {
            "support_spillover_cap": self.cap_sup,
            "issue_propagation_cap": self.cap_iss,
            "closure_spillover_cap": self.cap_cl,
            "outside_reoptimization_cap": self.cap_reopt,
        }

    def realized_breakdown(self) -> dict[str, float]:
        return {
            "support_spillover": self.delta_sup,
            "issue_propagation": self.delta_iss,
            "closure_spillover": self.delta_cl,
            "outside_reoptimization": self.delta_reopt,
        }


@dataclass(frozen=True)
class DisclosureSpec:
    id: str
    new_records: frozenset[str]
    description: str


@dataclass(frozen=True)
class ScenarioSpec:
    id: str
    theorem_demo_name: str
    actual: StackConfig
    baselines: tuple[StackConfig, ...]
    comparison: ComparisonSpec | None = None
    coupling_budgets: tuple[CouplingBudget, ...] = ()
    interactions: tuple[InteractionRule, ...] = ()
    disclosures: tuple[DisclosureSpec, ...] = ()
    horizon: int | None = None
    export_figure: bool = False
    notes: str = ""


@dataclass(frozen=True)
class CaseFile:
    family_id: str
    title: str
    kind: str
    frame_id: str
    anchors: tuple[str, ...]
    labels: dict[str, LegacyLabel]
    blocks: dict[str, BlockSpec]
    candidate_ontologies: tuple[CandidateOntology, ...]
    defaults: tuple[DefaultRule, ...]
    bundles: tuple[SupportBundle, ...]
    issues: tuple[IssueDefinition, ...]
    closure_rules: tuple[ClosureRule, ...]
    soft_requirements: tuple[SoftRequirement, ...]
    penalty_envelope: PenaltyEnvelope
    support_protocol_id: str
    threshold_family_id: str | None
    baseline_admissibility_id: str
    axioms: dict[str, Any]
    scenarios: tuple[ScenarioSpec, ...]
    description: str = ""


@dataclass(frozen=True)
class ViolationVector:
    prov: int = 0
    access: int = 0
    default: int = 0
    fit: int = 0

    def as_tuple(self) -> tuple[int, int, int, int]:
        return (self.prov, self.access, self.default, self.fit)


@dataclass(frozen=True)
class IssueStatus:
    issue_id: str
    label_id: str
    unresolved: bool
    tenure: int
    burden: float
    source_memory_tenure: int


@dataclass(frozen=True)
class IssueMemoryEntry:
    issue_id: str
    label_id: str
    unresolved: bool
    tenure: int


@dataclass(frozen=True)
class IssueState:
    statuses: tuple[IssueStatus, ...]
    memory: tuple[IssueMemoryEntry, ...]
    base_burden: float
    closure_burden: float
    penalty: float


@dataclass(frozen=True)
class BoundaryState:
    block_id: str
    ontology_id: str
    active_bundle_ids: tuple[str, ...]
    active_default_ids: tuple[str, ...]
    supported_labels: tuple[str, ...]
    outside_bundle_ids: tuple[str, ...]
    outside_labels: tuple[str, ...]
    unresolved_issue_ids: tuple[str, ...]
    open_closure_rule_ids: tuple[str, ...]
    active_interaction_ids: tuple[str, ...]
    support_conflict: bool
    fiber_id: str
    human_summary: str

    def summary(self) -> dict[str, Any]:
        return {
            "active_bundle_ids": list(self.active_bundle_ids),
            "active_default_ids": list(self.active_default_ids),
            "supported_labels": list(self.supported_labels),
            "outside_support_state": {
                "outside_bundle_ids": list(self.outside_bundle_ids),
                "outside_labels": list(self.outside_labels),
            },
            "outside_issue_state": {
                "unresolved_issue_ids": list(self.unresolved_issue_ids),
            },
            "outside_closure_state": {
                "open_closure_rule_ids": list(self.open_closure_rule_ids),
            },
            "conflict_interaction_state": {
                "support_conflict": self.support_conflict,
                "active_interaction_ids": list(self.active_interaction_ids),
            },
            "fiber_id": self.fiber_id,
            "human_summary": self.human_summary,
        }


@dataclass(frozen=True)
class ScoreBreakdown:
    ontology_id: str
    stack_id: str
    feasible: bool
    hard_excluded: bool
    violation_vector: ViolationVector
    hard_constraints: tuple[str, ...]
    derived_constraints: tuple[str, ...]
    contained_labels: tuple[str, ...]
    canonical_bundle_ids: tuple[str, ...]
    support_weight: float
    corroboration_bonus: float
    redundancy_penalty: float
    net_support: float
    issue_burden: float
    closure_burden: float
    penalty: float
    local_block_scores: dict[str, float]
    interaction_adjustments: dict[str, float]
    global_score: float
    issue_statuses: tuple[IssueStatus, ...]


@dataclass(frozen=True)
class LocalCertificate:
    block_id: str
    boundary_fiber_id: str
    realized_boundary_state: BoundaryState
    target_label: str
    rival_label: str
    target_min_local_score: float
    rival_max_local_score: float
    margin: float
    epsilon_hat: float
    audit_epsilon_hat: float
    exact_zero_coupling: bool
    coupling_breakdown: dict[str, float]
    audit_breakdown: dict[str, float]
    coupling_caps: dict[str, float | None]
    withheld_reason: str | None
    claim_status: str


@dataclass(frozen=True)
class DisclosureAudit:
    disclosure_id: str
    added_records: tuple[str, ...]
    defeated_defaults: tuple[str, ...]
    removed_bundles: tuple[str, ...]
    added_bundles: tuple[str, ...]
    before_preferred: tuple[str, ...]
    after_preferred: tuple[str, ...]
    repair_margin: float


@dataclass(frozen=True)
class CertificationManifest:
    path: Path
    payload: dict[str, Any]


@dataclass(frozen=True)
class ScenarioOutcome:
    family_id: str
    scenario_id: str
    theorem_demo_name: str
    manifests: tuple[CertificationManifest, ...]
    actual_preferred: tuple[str, ...]
    baseline_preferred: dict[str, tuple[str, ...]]
    scoreboards: dict[str, dict[str, ScoreBreakdown]]
    local_certificates: tuple[LocalCertificate, ...] = ()
    disclosure_audit: DisclosureAudit | None = None
    erasure_step: int | None = None
    auxiliary: dict[str, Any] = field(default_factory=dict)
