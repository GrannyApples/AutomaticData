from ruamel.yaml import YAML

from pipeline import registry
from pipeline.registry import load_schema, norm_name


def promotable(approvals: dict, schema: dict, min_sources: int = 2) -> dict[str, list[str]]:
    """
    Approved aliases that have been verified (approved for at least min_sources
    different sources) and do not yet exist in the registry: {field: [name, ...]}.
    Names that are already known or conflict with another field are skipped.
    """
    known = {norm_name(n) for field, spec in schema.items() for n in [field, *spec.get("synonyms", [])]}
    out = {}
    for field, rec in approvals.items():
        for key, alias in rec.get("aliases", {}).items():
            if alias.get("approved") is True and len(alias.get("sources", [])) >= min_sources and key not in known:
                out.setdefault(field, []).append(alias["column"])
    return out


def promote_approvals(approvals: dict, min_sources: int = 2, write: bool = False) -> dict[str, list[str]]:
    """Previews (write=False) or writes (write=True) verified aliases as synonyms in registry.yaml."""
    additions = promotable(approvals, load_schema(), min_sources)
    if write and additions:
        # ruamel bevarar kommentarer och formatering
        yaml = YAML()
        data = yaml.load(registry.SCHEMA_PATH.read_text(encoding="utf-8"))
        for field, names in additions.items():
            data["fields"][field]["synonyms"].extend(names)
        with registry.SCHEMA_PATH.open("w", encoding="utf-8") as f:
            yaml.dump(data, f)
    return additions