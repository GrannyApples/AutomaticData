"""Models: which entities and facts make up a schema, and validation of that."""
from pipeline.registry.entities import load_entities, resolve_entity
from pipeline.registry.load import load_registry

_META = {"synonyms", "entity", "attribute"}


def load_models(registry: dict | None = None) -> dict:
    registry = load_registry() if registry is None else registry
    return registry.get("models", {})


def available_models(registry: dict | None = None) -> list[str]:
    return sorted(load_models(registry))


def resolve_model(name: str, registry: dict | None = None) -> dict:
    registry = load_registry() if registry is None else registry
    models = load_models(registry)
    if name not in models:
        raise KeyError(f"Unknown model '{name}'. Available: {', '.join(sorted(models))}")

    model = dict(models[name])
    entities = load_entities(registry)
    for entity in model.get("entities", []):
        if entity not in entities:
            raise KeyError(f"Model '{name}' references unknown entity '{entity}'")
    return model


def _merge_field(schema: dict, field: str, new: dict) -> None:
    """Add a field, or merge a compatible duplicate (synonyms combined)."""
    if field not in schema:
        schema[field] = dict(new)
        return

    old = schema[field]
    old_core = {k: v for k, v in old.items() if k not in _META}
    new_core = {k: v for k, v in new.items() if k not in _META}
    if old_core != new_core:
        raise ValueError(f"Conflicting definition for field '{field}': {old_core} != {new_core}")

    meta = {k: v for k, v in {**old, **new}.items() if k in {"entity", "attribute"}}
    schema[field] = {
        **old_core,
        **meta,
        "synonyms": list(dict.fromkeys(old.get("synonyms", []) + new.get("synonyms", []))),
    }


def build_model_schema(model: str, registry: dict | None = None) -> dict:
    """Canonical schema for one model: its own `fields:`, its entities' fields
    and its facts' fields. There is no schema outside a model."""
    registry = load_registry() if registry is None else registry
    definition = resolve_model(model, registry)

    schema: dict = {}
    for field, spec in definition.get("fields", {}).items():
        _merge_field(schema, field, spec)

    for entity in definition.get("entities", []):
        for field, spec in resolve_entity(entity, registry).items():
            _merge_field(schema, field, spec)

    for fact in definition.get("facts", {}).values():
        for field, spec in fact.get("fields", {}).items():
            _merge_field(schema, field, spec)

    validate_model(model, schema, registry)
    return schema


def validate_model(model_name: str, schema: dict, registry: dict | None = None) -> None:
    registry = load_registry() if registry is None else registry
    model = resolve_model(model_name, registry)
    nodes = set(model.get("entities", [])) | set(model.get("facts", {}))

    for fact_name, fact in model.get("facts", {}).items():
        if not fact.get("grain"):
            raise ValueError(f"Fact '{fact_name}' must define its grain")
        for field in fact["grain"]:
            if field not in schema:
                raise ValueError(f"Fact '{fact_name}' grain references unknown field '{field}'")
        for field in fact.get("measures", []):
            if field not in schema:
                raise ValueError(f"Fact '{fact_name}' references unknown measure '{field}'")

    kinds = {"one_to_one", "one_to_many", "many_to_one", "many_to_many"}
    for rel in model.get("relationships", []):
        for end, label in (("from", "source"), ("to", "target")):
            if rel.get(end) not in nodes:
                raise ValueError(f"Relationship references unknown {label} '{rel.get(end)}'")
        if rel.get("type") not in kinds:
            raise ValueError(f"Unsupported relationship type: '{rel.get('type')}'")