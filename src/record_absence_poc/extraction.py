from __future__ import annotations

from .types import DefaultRule, StackConfig, SupportBundle


def active_default_ids(stack: StackConfig, default_rules: tuple[DefaultRule, ...]) -> tuple[str, ...]:
    active = []
    for rule in default_rules:
        if not rule.trigger_records.issubset(stack.records):
            continue
        if rule.defeated_by_records.intersection(stack.records):
            continue
        active.append(rule.id)
    return tuple(sorted(active))


def extracted_support_labels(stack: StackConfig, default_rules: tuple[DefaultRule, ...]) -> tuple[str, ...]:
    labels = set()
    active = set(active_default_ids(stack, default_rules))
    for rule in default_rules:
        if rule.id in active:
            labels.update(rule.supports)
    return tuple(sorted(labels))


def triggered_bundle_ids(
    stack: StackConfig,
    bundles: tuple[SupportBundle, ...],
    active_defaults: tuple[str, ...],
) -> tuple[str, ...]:
    active_default_set = set(active_defaults)
    triggered = []
    for bundle in bundles:
        if not bundle.trigger_records.issubset(stack.records):
            continue
        if bundle.forbidden_records.intersection(stack.records):
            continue
        if not bundle.required_defaults.issubset(active_default_set):
            continue
        triggered.append(bundle.id)
    return tuple(sorted(triggered))
