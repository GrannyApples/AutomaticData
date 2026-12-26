
from rapidfuzz import fuzz, process

from pipeline.registry import load_schema, norm_name, load_settings




def _approved_aliases(approvals: dict) -> list[tuple[str, str]]:
    """normalized names, standardfields for all accepted aliases."""
    return [
        (key, field)
        for field, rec in approvals.items()
        for key, alias in rec.get("aliases", {}).items()
        if alias.get("approved") is True
    ]
#set rather than list to remove duplicates.
def _rejected_pairs(approvals: dict) -> set[tuple[str, str]]:
    return {
        (key, field)
        for field, rec in approvals.items()
        for key, alias in rec.get("aliases", {}).items()
        if alias.get("approved") is False
    }

#this entire function is heavily coded with help from AI because I do not have enough expertise in fuzzy search
#or how to properly structure schema validation for flagging and sorting in a good way.
def map_columns(columns, schema = None, threshold= None, approvals = None):
    """
    Maps sourcecolumns against standardfields. Unknown columns are flagged, never removed."""
    schema = schema or load_schema()
    threshold = load_settings()["suggest_threshold"] if threshold is None else threshold
    approvals = approvals or {}

    candidates = {}
    for canonical, spec in schema.items():
        for key in [canonical, *spec.get("synonyms", [])]:
            candidates.setdefault(norm_name(key), set()).add(canonical)

    approved = [(k,f) for k,f in _approved_aliases(approvals) if f in schema]
    for key, field in approved:
        candidates.setdefault(key, set()).add(field)

    approved_keys = {key for key, _ in approved}
    rejected = _rejected_pairs(approvals)

    lookup = {k: next(iter(v)) for k, v in candidates.items() if len(v) ==1}
    conflicts = {k: sorted(v) for k, v in candidates.items() if len(v) > 1}




    mapped, remaining, ambiguous, from_memory = {}, [], {}, []
    for col in columns:
        key= norm_name(col)
        if key in conflicts:
            ambiguous[col] = conflicts[key]
            continue

        target = lookup.get(key)
        if target is None or target in mapped.values():
            remaining.append(col)
        else:
            mapped[col] = target
            if key in approved_keys:
                from_memory.append(col)

    free = {k: v for k, v in lookup.items() if v not in mapped.values()}
    suggested, unmatched = {}, []
    for col in remaining:
        key = norm_name(col)
        pick = None
        if free:
            for cand, score, _ in process.extract(key, list(free), scorer=fuzz.WRatio, limit=5):
                if score < threshold:
                    break
                if (key, free[cand]) not in rejected:
                    pick = (cand, score)
                    break


        if pick:
            suggested[col] = {"target": free[pick[0]], "matched_on": pick[0], "score": round(pick[1], 1)}
        else:
            unmatched.append(col)

    flagged = [c for c in columns if c in unmatched or c in ambiguous]
    return {
        "mapped": mapped,
        "suggested": suggested,
        "flagged": flagged,
        "ambiguous": ambiguous,
        "missing": [f for f in schema if f not in mapped.values()],
        "from_memory": from_memory,
    }

def apply_mapping(df, result: dict, approved: dict | None = None, schema: dict | None = None):
    """
    Rename columns according to mapping.

    Only exact matches and explicitly approved suggestions are applied.
    Unknown columns are preserved.

    approved: {source_column: canonical_field}
    """

    approved = approved or {}
    schema = load_schema() if schema is None else schema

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