from ruamel.yaml import YAML

from pipeline import registry
from pipeline.registry import build_model_schema, resolve_model
from pipeline.registry.load import norm_name


def promotable(approvals: dict, schema: dict, min_sources: int = 2) -> dict[str, list[str]]:
    """
    Approved aliases that have been verified (approved for at least min_sources
    different sources) and do not yet exist in the schema: {field: [name, ...]}.
    Names that are already known or conflict with another field are skipped.
    """
    known = {norm_name(n) for field, spec in schema.items() for n in [field, *spec.get("synonyms", [])]}
    out = {}
    for field, rec in approvals.items():
        for key, alias in rec.get("aliases", {}).items():
            if alias.get("approved") is True and len(alias.get("sources", [])) >= min_sources and key not in known:
                out.setdefault(field, []).append(alias["column"])
    return out


def promote_approvals(
    approvals: dict, model: str, min_sources: int = 2, write: bool = False
) -> dict[str, dict[str, list[str]]]:
    """
    Previews (write=False) or writes (write=True) verified aliases as synonyms in registry.yaml.

    Returns {"model_fields": {...}, "manual": {...}}:
    - model_fields: fields the model owns (models.<model>.fields); written to the registry.
    - manual: fields that come from entities or facts. Their synonyms are generated from
      the attribute definitions, so they must be added under `attributes:` by hand.
    """
    resolve_model(model)
    schema = build_model_schema(model)
    additions = promotable(approvals, schema, min_sources)

    owned = {}
    manual = {}
    yaml = YAML()
    data = yaml.load(registry.SCHEMA_PATH.read_text(encoding="utf-8"))
    model_fields = data["models"][model].get("fields") or {}
    for field, names in additions.items():
        (owned if field in model_fields else manual)[field] = names

    if write and owned:
        # ruamel preserves comments and formatting
        for field, names in owned.items():
            model_fields[field].setdefault("synonyms", []).extend(names)
        with registry.SCHEMA_PATH.open("w", encoding="utf-8") as f:
            yaml.dump(data, f)

    return {"model_fields": owned, "manual": manual}