from __future__ import annotations

from .types import LicensedEdge, SupportBundle


def licensed_bundles(
    bundle_ids: tuple[str, ...],
    bundles: tuple[SupportBundle, ...],
) -> tuple[SupportBundle, ...]:
    allowed = set(bundle_ids)
    return tuple(bundle for bundle in bundles if bundle.id in allowed)


def licensed_edges(bundles: tuple[SupportBundle, ...]) -> tuple[LicensedEdge, ...]:
    edges: list[LicensedEdge] = []
    for bundle in bundles:
        edges.extend(bundle.edges)
    return tuple(edges)
