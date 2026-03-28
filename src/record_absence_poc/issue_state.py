from __future__ import annotations

from .types import (
    ClosureRule,
    IssueDefinition,
    IssueMemoryEntry,
    IssueState,
    IssueStatus,
    PenaltyEnvelope,
)


def burden_value(kind: str, params: dict[str, float], tenure: int) -> float:
    if kind == "linear":
        slope = params.get("slope", 1.0)
        intercept = params.get("intercept", 0.0)
        return slope * tenure + intercept
    if kind == "quadratic":
        scale = params.get("scale", 1.0)
        intercept = params.get("intercept", 0.0)
        return scale * (tenure**2) + intercept
    raise ValueError(f"Unsupported burden kind: {kind}")


def _memory_lookup(issue_memory: dict[str, dict[str, int]], label_id: str, issue_id: str) -> int:
    return int(issue_memory.get(label_id, {}).get(issue_id, 0))


def transition_issue_memory(
    records: frozenset[str],
    issue_memory: dict[str, dict[str, int]],
    issues: tuple[IssueDefinition, ...],
) -> tuple[IssueMemoryEntry, ...]:
    entries: list[IssueMemoryEntry] = []
    for issue in issues:
        triggered = issue.trigger_records.issubset(records)
        resolved = bool(issue.resolved_by_records.intersection(records))
        unresolved = triggered and not resolved
        prior_tenure = _memory_lookup(issue_memory, issue.label_id, issue.id)
        tenure = prior_tenure + 1 if unresolved else 0
        entries.append(
            IssueMemoryEntry(
                issue_id=issue.id,
                label_id=issue.label_id,
                unresolved=unresolved,
                tenure=tenure,
            )
        )
    return tuple(entries)


def issue_memory_dict(entries: tuple[IssueMemoryEntry, ...]) -> dict[str, dict[str, int]]:
    memory: dict[str, dict[str, int]] = {}
    for entry in entries:
        memory.setdefault(entry.label_id, {})[entry.issue_id] = entry.tenure
    return memory


def compute_issue_state(
    labels: frozenset[str],
    records: frozenset[str],
    issue_memory: dict[str, dict[str, int]],
    issues: tuple[IssueDefinition, ...],
    closure_rules: tuple[ClosureRule, ...],
    penalty_envelope: PenaltyEnvelope,
) -> IssueState:
    statuses: list[IssueStatus] = []
    memory = transition_issue_memory(records, issue_memory, issues)
    base_burden = 0.0
    closure_burden = 0.0

    for issue in issues:
        if issue.label_id not in labels:
            continue
        triggered = issue.trigger_records.issubset(records)
        resolved = bool(issue.resolved_by_records.intersection(records))
        unresolved = triggered and not resolved
        prior_tenure = _memory_lookup(issue_memory, issue.label_id, issue.id)
        tenure = prior_tenure if unresolved else 0
        burden = burden_value(issue.burden_kind, issue.burden_params, tenure) if unresolved else 0.0
        statuses.append(
            IssueStatus(
                issue_id=issue.id,
                label_id=issue.label_id,
                unresolved=unresolved,
                tenure=tenure,
                burden=burden,
                source_memory_tenure=prior_tenure,
            )
        )
        base_burden += burden

    for rule in closure_rules:
        if rule.label_id not in labels:
            continue
        if rule.missing_records.difference(records):
            closure_burden += rule.burden

    penalty = penalty_envelope.burden_weight * base_burden + penalty_envelope.closure_weight * closure_burden
    return IssueState(
        statuses=tuple(statuses),
        memory=memory,
        base_burden=base_burden,
        closure_burden=closure_burden,
        penalty=penalty,
    )
