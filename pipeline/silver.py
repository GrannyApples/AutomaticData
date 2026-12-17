import re
from pipeline.paths import SCHEMA_DIR
import yaml
from rapidfuzz import fuzz, process

SCHEMA_PATH = SCHEMA_DIR / "registry.yaml"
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

def apply_mapping(df, result: dict, approved: dict | None = None):
    """
    Döper om kolumner enligt mappningen. Bara exakta träffar och uttryckligen
    godkända förslag tillämpas. Övriga kolumner behålls oförändrade.
    approved: {källkolumn: standardfält}, måste vara kolumner som föreslagits.
    """
    approved = approved or {}
    schema = load_schema()

    not_suggested = set(approved) - set(result["suggested"])
    if not_suggested:
        raise ValueError(f"Kan bara godkänna föreslagna kolumner, inte: {sorted(not_suggested)}")

    rename = dict(result["mapped"])
    for col, target in approved.items():
        if target not in schema:
            raise ValueError(f"'{target}' finns inte i standardschemat")
        if target in rename.values():
            raise ValueError(f"'{target}' är redan mappat från en annan kolumn")
        rename[col] = target

    out = df.rename(columns=rename)
    assert len(out) == len(df) and len(out.columns) == len(df.columns), "Data tappades"

    report = {
        "rows_in": len(df),
        "rows_out": len(out),
        "renamed": rename,
        "pending_suggestions": [c for c in result["suggested"] if c not in approved],
        "unmapped": result["flagged"],
    }
    return out, report