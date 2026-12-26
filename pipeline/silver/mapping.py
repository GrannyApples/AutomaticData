from pipeline.registry import load_registry, load_settings
from pipeline.silver.matching import (
    build_index, match_entity, match_exact, match_fuzzy, rejected_pairs,
)


def map_columns(columns, schema, threshold=None, approvals=None, registry=None):
    """Map source columns to standard fields. Unknown columns are flagged, never removed."""
    threshold = load_settings()["suggest_threshold"] if threshold is None else threshold
    approvals = approvals or {}
    registry = load_registry() if registry is None else registry

    lookup, conflicts, approved_keys = build_index(schema, approvals)
    mapped, remaining, ambiguous, from_memory = match_exact(columns, lookup, conflicts, approved_keys)

    suggested, more_ambiguous, blocked, rest = match_entity(remaining, schema, registry, mapped)
    ambiguous.update(more_ambiguous)

    free = {k: v for k, v in lookup.items() if v not in mapped.values()}
    fuzzy, unmatched = match_fuzzy(rest, free, threshold, rejected_pairs(approvals)) if free else ({}, rest)
    suggested.update(fuzzy)

    unmatched = [*blocked, *unmatched]
    return {
        "mapped": mapped,
        "suggested": suggested,
        "flagged": [c for c in columns if c in unmatched or c in ambiguous],
        "ambiguous": ambiguous,
        "missing": [f for f in schema if f not in mapped.values()],
        "from_memory": from_memory,
    }


def apply_mapping(df, result: dict, approved: dict | None = None, *, schema: dict):
    """
    Rename columns according to mapping.

    Only exact matches and explicitly approved suggestions are applied.
    Unknown columns are preserved.

    approved: {source_column: canonical_field}
    """

    approved = approved or {}

    not_suggested = set(approved) - set(result["suggested"])
    if not_suggested:
        raise ValueError(f"Can only approve suggested columns, Not: {sorted(not_suggested)}")

    rename = dict(result["mapped"])
    for col, target in approved.items():
        if target not in schema:
            raise ValueError(f"'{target}' does not exist in standardschema")
        if target in rename.values():
            raise ValueError(f"'{target}' is already mapped from a different column")
        rename[col] = target

    out = df.rename(columns=rename)
    assert len(out) == len(df) and len(out.columns) == len(df.columns), "Data lost"

    report = {
        "rows_in": len(df),
        "rows_out": len(out),
        "renamed": rename,
        "pending_suggestions": [c for c in result["suggested"] if c not in approved],
        "unmapped": result["flagged"],
    }
    return out, report