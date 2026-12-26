"""Attributes, groups and entities -> canonical fields.

Every resolved field carries `entity` and `attribute`, so nobody has to
split names like 'customer_name' back into parts.
"""
from pipeline.registry.load import load_registry, norm_name


def load_attributes(registry: dict | None = None) -> dict:
    registry = load_registry() if registry is None else registry
    return registry.get("attributes", {})


def load_attribute_groups(registry: dict | None = None) -> dict:
    registry = load_registry() if registry is None else registry
    return registry.get("attribute_groups", {})


def load_entities(registry: dict | None = None) -> dict:
    registry = load_registry() if registry is None else registry
    return registry.get("entities", {})


def resolve_attribute(name: str, registry: dict | None = None) -> dict:
    attributes = load_attributes(registry)
    if name not in attributes:
        raise KeyError(f"Unknown attribute: {name}")
    return dict(attributes[name])


def _resolve_entity(name: str, registry: dict, visited: frozenset = frozenset()) -> dict:
    """local attribute name -> attribute name, after extends/includes."""
    entities = load_entities(registry)
    if name not in entities:
        raise KeyError(f"Unknown entity: {name}")
    if name in visited:
        raise ValueError(f"Circular entity inheritance: {name}")

    definition = entities[name]
    resolved: dict = {}

    if parent := definition.get("extends"):
        resolved.update(_resolve_entity(parent, registry, visited | {name}))

    groups = load_attribute_groups(registry)
    for group in definition.get("includes", []):
        if group not in groups:
            raise KeyError(f"Unknown attribute group: {group}")
        resolved.update(groups[group])

    resolved.update(definition.get("attributes", {}))

    attributes = load_attributes(registry)
    for local, attribute in resolved.items():
        if attribute not in attributes:
            raise KeyError(
                f"Entity '{name}' attribute '{local}' references unknown attribute '{attribute}'"
            )
    return resolved


def entity_aliases(name: str, registry: dict) -> list[str]:
    """Normalised names an entity can be called: itself plus optional `synonyms:`."""
    spec = load_entities(registry)[name] or {}
    return list(dict.fromkeys(norm_name(a) for a in [name, *(spec.get("synonyms") or [])]))


def resolve_entity(name: str, registry: dict | None = None) -> dict:
    """customer + name -> customer_name {type, synonyms, entity, attribute}.

    Synonyms get the entity prefix ('customer name'), so a bare 'name'
    never points at one specific entity.
    """
    registry = load_registry() if registry is None else registry
    attributes = load_attributes(registry)
    aliases = entity_aliases(name, registry)

    fields = {}
    for local, attribute in _resolve_entity(name, registry).items():
        spec = dict(attributes[attribute])
        # generic synonyms only when the local name IS the attribute
        # (customer.loyalty_id must not inherit id's 'key'/'identifier')
        generic = spec.get("synonyms", []) if local == attribute else []
        spec["synonyms"] = list(dict.fromkeys(
            f"{alias} {word}" for alias in aliases for word in [local, *generic]
        ))
        spec["entity"] = name
        spec["attribute"] = local
        fields[f"{name}_{local}"] = spec
    return fields


def load_all_entity_schemas(registry: dict | None = None) -> dict:
    registry = load_registry() if registry is None else registry
    return {name: resolve_entity(name, registry) for name in load_entities(registry)}