import pytest

from pipeline.registry import build_model_schema, resolve_entity

#Created with AI by sending it registry.yaml and registry.py

@pytest.fixture
def registry():
    return {
        "attributes": {
            "id": {
                "type": "id",
                "synonyms": ["identifier"],
            },
            "name": {
                "type": "text",
                "synonyms": ["name"],
            },
            "city": {
                "type": "text",
                "synonyms": ["city"],
            },
        },
        "attribute_groups": {
            "address": {
                "city": "city",
            },
        },
        "entities": {
            "person": {
                "attributes": {
                    "id": "id",
                    "name": "name",
                },
                "includes": ["address"],
            },
            "customer": {
                "extends": "person",
                "attributes": {
                    "customer_id": "id",
                },
            },
        },
        "models": {
            "sales": {
                "fields": {
                    "customer_id": {
                        "type": "id",
                        "synonyms": ["customerid"],
                    }
                },
                "entities": ["customer"],
                "facts": {
                    "order_line": {
                        "fields": {
                            "order_line_quantity": {
                                "type": "int",
                            },
                        },
                        "grain": ["customer_id"],
                        "measures": ["order_line_quantity"],
                    }
                },
                "relationships": [
                    {
                        "from": "order_line",
                        "to": "customer",
                        "type": "many_to_one",
                    }
                ],
            }
        },
    }


def test_entity_inherits_parent_attributes(registry):
    fields = resolve_entity("customer", registry)

    assert "customer_id" in fields
    assert "customer_name" in fields
    assert "customer_city" in fields


def test_entity_uses_attribute_types(registry):
    fields = resolve_entity("customer", registry)

    assert fields["customer_name"]["type"] == "text"
    assert fields["customer_id"]["type"] == "id"


def test_entity_fields_know_their_entity_and_attribute(registry):
    fields = resolve_entity("customer", registry)

    assert fields["customer_name"]["entity"] == "customer"
    assert fields["customer_name"]["attribute"] == "name"


def test_entity_synonyms_carry_the_entity_prefix(registry):
    synonyms = resolve_entity("customer", registry)["customer_name"]["synonyms"]

    assert "customer name" in synonyms
    assert "name" not in synonyms                  # a bare 'name' must not point at one entity


def test_model_schema_contains_model_entity_and_fact_fields(registry):
    schema = build_model_schema("sales", registry)

    assert "customer_id" in schema
    assert "customer_name" in schema
    assert "customer_city" in schema
    assert "order_line_quantity" in schema


def test_model_merges_compatible_field_definitions(registry):
    schema = build_model_schema("sales", registry)

    assert schema["customer_id"]["type"] == "id"
    assert "customerid" in schema["customer_id"]["synonyms"]            # from the model's own field
    assert "customer identifier" in schema["customer_id"]["synonyms"]   # from the entity, with prefix
    assert schema["customer_id"]["entity"] == "customer"


def test_unknown_entity_raises_error(registry):
    with pytest.raises(KeyError):
        resolve_entity("unknown", registry)


def test_circular_inheritance_raises_error(registry):
    registry["entities"]["person"]["extends"] = "customer"

    with pytest.raises(ValueError, match="Circular"):
        resolve_entity("customer", registry)


def test_unknown_fact_measure_raises_error(registry):
    registry["models"]["sales"]["facts"]["order_line"][
        "measures"
    ] = ["does_not_exist"]

    with pytest.raises(ValueError, match="unknown measure"):
        build_model_schema("sales", registry)


def test_unknown_relationship_target_raises_error(registry):
    registry["models"]["sales"]["relationships"][0]["to"] = "missing"

    with pytest.raises(ValueError, match="unknown target"):
        build_model_schema("sales", registry)