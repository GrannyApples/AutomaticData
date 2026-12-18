import pytest

from pipeline.approvals import approve, load_approvals, reject
from pipeline.silver import map_columns


def test_approved_suggestion_is_mapped_next_time(tmp_path):
    path = tmp_path / "approvals.json"
    cols = ["price_sek", "Discount"]

    assert list(map_columns(cols, approvals=load_approvals(path))["suggested"]) == ["price_sek"]

    approve("price_sek", "unit_price", source="webshop", path=path)
    result = map_columns(cols, approvals=load_approvals(path))

    assert result["mapped"]["price_sek"] == "unit_price"
    assert result["from_memory"] == ["price_sek"]
    assert result["suggested"] == {}


def test_rejected_pair_is_not_suggested_again(tmp_path):
    path = tmp_path / "approvals.json"
    two = ["price_sek", "price_total"]
    assert sorted(map_columns(two, approvals=load_approvals(path))["suggested"]) == two

    reject("price_total", "unit_price", source="webshop", path=path)
    result = map_columns(two, approvals=load_approvals(path))

    assert list(result["suggested"]) == ["price_sek"]
    assert result["flagged"] == ["price_total"]


def test_unknown_target_is_refused(tmp_path):
    with pytest.raises(ValueError):
        approve("x", "nonsense", source="webshop", path=tmp_path / "approvals.json")