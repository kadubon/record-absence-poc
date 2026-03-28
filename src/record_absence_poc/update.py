from __future__ import annotations

from .issue_state import issue_memory_dict
from .types import IssueDefinition
from .extraction import active_default_ids, triggered_bundle_ids
from .types import CaseFile, DisclosureAudit, DisclosureSpec, ScenarioSpec, StackConfig


def _reconciled_issue_memory(
    records: frozenset[str],
    prior_issue_memory: dict[str, dict[str, int]],
    issues: tuple[IssueDefinition, ...],
) -> dict[str, dict[str, int]]:
    updated = issue_memory_dict(tuple())
    for issue in issues:
        triggered = issue.trigger_records.issubset(records)
        resolved = bool(issue.resolved_by_records.intersection(records))
        unresolved = triggered and not resolved
        prior_tenure = int(prior_issue_memory.get(issue.label_id, {}).get(issue.id, 0))
        updated.setdefault(issue.label_id, {})[issue.id] = prior_tenure if unresolved else 0
    return updated


def apply_disclosure(
    stack: StackConfig,
    disclosure: DisclosureSpec,
    issues: tuple[IssueDefinition, ...] = (),
) -> StackConfig:
    records = frozenset(set(stack.records).union(disclosure.new_records))
    return StackConfig(
        id=f"{stack.id}+{disclosure.id}",
        records=records,
        issue_memory=_reconciled_issue_memory(records, stack.issue_memory, issues),
        rank=stack.rank,
        description=f"{stack.description} updated with {disclosure.id}".strip(),
    )


def disclosure_audit(
    *,
    case_file: CaseFile,
    scenario: ScenarioSpec,
    disclosure: DisclosureSpec,
    before_stack: StackConfig,
    after_stack: StackConfig,
    before_preferred: tuple[str, ...],
    after_preferred: tuple[str, ...],
    repair_margin: float,
) -> DisclosureAudit:
    before_defaults = set(active_default_ids(before_stack, case_file.defaults))
    after_defaults = set(active_default_ids(after_stack, case_file.defaults))
    before_bundles = set(triggered_bundle_ids(before_stack, case_file.bundles, tuple(sorted(before_defaults))))
    after_bundles = set(triggered_bundle_ids(after_stack, case_file.bundles, tuple(sorted(after_defaults))))
    return DisclosureAudit(
        disclosure_id=disclosure.id,
        added_records=tuple(sorted(disclosure.new_records)),
        defeated_defaults=tuple(sorted(before_defaults - after_defaults)),
        removed_bundles=tuple(sorted(before_bundles - after_bundles)),
        added_bundles=tuple(sorted(after_bundles - before_bundles)),
        before_preferred=before_preferred,
        after_preferred=after_preferred,
        repair_margin=repair_margin,
    )
