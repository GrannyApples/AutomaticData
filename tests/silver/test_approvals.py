import pytest

from pipeline.silver.approvals import approve, load_approvals, reject
from pipeline.silver.mapping import map_columns


def test_approved_suggestion_is_mapped_next_time(tmp_path, schema):
    path = tmp_path / "approvals.json"
    cols = ["price_sek", "Discount"]

    assert list(map_columns(cols, schema, approvals=load_approvals(path))["suggested"]) == ["price_sek"]

    approve("price_sek", "unit_price", source="webshop", path=path)
    result = map_columns(cols,schema, approvals=load_approvals(path))

    assert result["mapped"]["price_sek"] == "unit_price"
    assert result["from_memory"] == ["price_sek"]
    assert result["suggested"] == {}


def test_rejected_pair_is_not_suggested_again(tmp_path, schema):
    path = tmp_path / "approvals.json"
    two = ["price_sek", "price_total"]
    assert sorted(map_columns(two, schema, approvals=load_approvals(path))["suggested"]) == two

    reject("price_total", "unit_price", source="webshop", path=path)
    result = map_columns(two,schema, approvals=load_approvals(path))

    assert list(result["suggested"]) == ["price_sek"]
    assert result["flagged"] == ["price_total"]


def test_unknown_target_is_refused(tmp_path, schema):
    with pytest.raises(ValueError):
        approve("x", "nope", path=tmp_path / "approvals.json", schema=schema)


def test_a_new_approval_does_not_overwrite_an_earlier_one(tmp_path, schema):
    path = tmp_path / "approvals.json"
    approve("Amount", "unit_price", source="company_a", path=path)
    approve("Amount", "quantity", source="company_b", path=path)

    stored = load_approvals(path)
    assert stored["unit_price"]["aliases"]["amount"]["approved"] is True
    assert stored["quantity"]["aliases"]["amount"]["approved"] is True      # båda beslut finns kvar

    result = map_columns(["Amount"], schema, approvals=stored)
    assert result["mapped"] == {}                                           # gissar inte
    assert result["ambiguous"] == {"Amount": ["quantity", "unit_price"]}
    assert result["flagged"] == ["Amount"]


def test_same_alias_from_two_sources_keeps_both_sources(tmp_path):
    path = tmp_path / "approvals.json"
    approve("price_sek", "unit_price", source="company_a", path=path)
    approve("Price SEK", "unit_price", source="company_b", path=path)

    aliases = load_approvals(path)["unit_price"]["aliases"]
    assert list(aliases) == ["pricesek"]                                    # ett alias, inte två
    assert aliases["pricesek"]["sources"] == ["company_a", "company_b"]


def test_rejection_can_be_reversed_and_does_not_touch_other_fields(tmp_path):
    path = tmp_path / "approvals.json"
    approve("price_sek", "unit_price", source="company_a", path=path)
    reject("price_sek", "quantity", source="company_a", path=path)
    stored = load_approvals(path)
    assert stored["unit_price"]["aliases"]["pricesek"]["approved"] is True
    assert stored["quantity"]["aliases"]["pricesek"]["approved"] is False

    approve("price_sek", "quantity", source="company_b", path=path)         # ångrar avvisningen
    assert load_approvals(path)["quantity"]["aliases"]["pricesek"]["approved"] is True


def test_name_without_letters_or_digits_is_refused(tmp_path):
    with pytest.raises(ValueError):
        approve("---", "unit_price", path=tmp_path / "approvals.json")