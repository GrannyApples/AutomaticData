"""The matching tiers used by map_columns. Each tier does one thing.

exact  -> name / synonym / approved alias
entity -> column name = entity prefix + attribute suffix ('Company Name')
fuzzy  -> similar name, only ever a suggestion
"""
from collections import Counter
from rapidfuzz import fuzz, process

from pipeline.registry.entities import load_attributes, load_entities, entity_aliases
from pipeline.registry.load import norm_name


def _vocab(names_and_specs) -> dict[str, str]:
    return {
        norm_name(alias): name
        for name, spec in names_and_specs
        for alias in [name, *((spec or {}).get("synonyms") or [])]
    }


def parse_column(column: str, registry: dict) -> tuple[str | None, str | None]:
    """'Customer Name' -> ('customer','name'); 'Name' -> (None,'name'); 'Company' -> ('company',None)."""
    key = norm_name(column)
    attrs = _vocab(load_attributes(registry).items())
    if key in attrs:
        return None, attrs[key]

    entities = {a: e for e in load_entities(registry) for a in entity_aliases(e, registry)}
    for alias in sorted(entities, key=len, reverse=True):
        if key == alias:
            return entities[alias], None
        if key.startswith(alias) and key[len(alias):] in attrs:
            return entities[alias], attrs[key[len(alias):]]
    return None, None



def approved_aliases(approvals: dict) -> list[tuple[str, str]]:
    return [(k, f) for f, rec in approvals.items()
            for k, a in rec.get("aliases", {}).items() if a.get("approved") is True]


def rejected_pairs(approvals: dict) -> set[tuple[str, str]]:
    return {(k, f) for f, rec in approvals.items()
            for k, a in rec.get("aliases", {}).items() if a.get("approved") is False}


def build_index(schema: dict, approvals: dict):
    """normalized name -> set of fields; plus which keys came from approvals."""
    candidates: dict[str, set] = {}
    for field, spec in schema.items():
        for name in [field, *spec.get("synonyms", [])]:
            candidates.setdefault(norm_name(name), set()).add(field)

    approved = [(k, f) for k, f in approved_aliases(approvals) if f in schema]
    for key, field in approved:
        candidates.setdefault(key, set()).add(field)

    lookup = {k: next(iter(v)) for k, v in candidates.items() if len(v) == 1}
    conflicts = {k: sorted(v) for k, v in candidates.items() if len(v) > 1}
    return lookup, conflicts, {k for k, _ in approved}


def match_exact(columns, lookup, conflicts, approved_keys):
    mapped, remaining, ambiguous, from_memory = {}, [], {}, []
    for col in columns:
        key = norm_name(col)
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
    return mapped, remaining, ambiguous, from_memory


def match_entity(remaining, schema, registry, mapped):
    """Returns (suggested, ambiguous, blocked, rest).

    blocked = column is a known attribute but every matching field is taken;
    it is flagged instead of being sent to fuzzy matching.
    """
    taken = set(mapped.values())
    votes = Counter(schema[f].get("entity") for f in taken if f in schema)

    suggested, ambiguous, blocked, rest = {}, {}, [], []
    for col in remaining:
        entity, attr = parse_column(col, registry)
        if attr is None:
            rest.append(col)
            continue
        found = sorted(
            (f for f, s in schema.items()
             if f not in taken and s.get("attribute") == attr
             and (entity is None or s.get("entity") == entity)),
            key=lambda f: (-votes[schema[f].get("entity")], f),
        )
        if len(found) > 1:
            ambiguous[col] = found
        elif found:
            suggested[col] = {"target": found[0], "matched_on": "prefix+suffix", "score": 80.0}
        else:
            blocked.append(col)
    return suggested, ambiguous, blocked, rest



def match_fuzzy(rest, free: dict, threshold: float, rejected: set):
    suggested, unmatched = {}, []
    for col in rest:
        key = norm_name(col)
        pick = None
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
    return suggested, unmatched