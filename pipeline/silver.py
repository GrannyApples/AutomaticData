import re
from pathlib import Path

import yaml
from rapidfuzz import fuzz, process

SCHEMA_PATH = Path(__file__).resolve().parent.parent / "schema" / "registry.yaml"
SUGGEST_THRESHOLD = 85

def load_schema() -> dict:
    return yaml.safe_load(SCHEMA_PATH.read_text(encoding="utf-8"))["fields"]


def norm_name(name: str) -> str:
    """'Customer ID' och 'customer_id' blir båda 'customerid'."""
    return re.sub(r"[^a-z0-9]", "", name.lower())


#this entire function is heavily coded with help from AI because I do not have enough expertise in fuzzy search
#or how to properly structure schema validation for flagging and sorting in a good way.
def map_columns(columns, schema = None, threshold= SUGGEST_THRESHOLD, approvals = None):
    """Mappar källkolumner mot standardfälten. Okända kolumner flaggas, de tas aldrig bort."""
    schema = schema or load_schema()
    approvals = approvals or {}

    lookup = {}
    for canonical, spec in schema.items():
        for key in [canonical, *spec.get("synonyms", [])]:
            lookup[norm_name(key)] = canonical

    approved_keys = set()
    for key, rec in approvals.items():
        if rec.get("approved") in schema:
            lookup[key] = rec["approved"]
            approved_keys.add(key)

    rejected = {(key, t) for key, rec in approvals.items() for t in rec.get("rejected", [])}


    mapped, remaining, from_memory = {}, [], []
    for col in columns:
        key= norm_name(col)
        target = lookup.get(key)
        if target is None or target in mapped.values():
            remaining.append(col)
        else:
            mapped[col] = target
            if key in approved_keys:
                from_memory.append(col)

    free = {k: v for k, v in lookup.items() if v not in mapped.values()}
    suggested, flagged = {}, []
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
            flagged.append(col)
    return {
        "mapped": mapped,
        "suggested": suggested,
        "flagged": flagged,
        "missing": [f for f in schema if f not in mapped.values()],
        "from_memory": from_memory,
    }