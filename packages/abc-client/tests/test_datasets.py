import pytest

from abc_client.datasets import (
    build_filters,
    dataset_filter,
    hierarchy_members,
    list_features,
    resolve_dataset,
    resolve_feature,
)
from abc_client.errors import AbcError
from conftest import FakeClient


def test_resolve_by_id_and_by_title():
    c = FakeClient({})
    assert resolve_dataset(c, "QZQ2QBMU4T5I47D1K4F")["version"] == "v3"
    assert resolve_dataset(c, "10X SCRNASEQ WHOLE BRAIN")["dataset_id"] == "Q1NCWWPG6FZ0DNIXJBQ"


def test_version_comes_from_the_server_not_a_default():
    """v0 is common enough to look like a default; a dataset on v3 must keep v3."""
    ds = resolve_dataset(FakeClient({}), "HMBA-10XMultiome-BG-Cross-Species")
    assert dataset_filter(ds) == {"dataCollectionReferenceId": "EIUALPYNGZ5VU7Y2Y02",
                                  "datasetReferenceId": "QZQ2QBMU4T5I47D1K4F",
                                  "version": "v3"}


def test_ambiguous_title_names_the_candidates():
    with pytest.raises(AbcError, match=r"DUPA.*DUPB"):
        resolve_dataset(FakeClient({}), "Neurons")


def test_unknown_dataset_points_at_the_listing():
    with pytest.raises(AbcError, match="abc-atlas datasets"):
        resolve_dataset(FakeClient({}), "nope")


def test_hierarchies_are_flattened_root_first(wmb):
    feats = list_features(FakeClient({}), wmb)
    tax = [f for f in feats if f["hierarchy_id"] == "TAX"]
    assert [(f["title"], f["level"]) for f in tax] == [("Class", 0), ("Subclass", 1)]
    # The hierarchy itself is a grouping, not a feature cells carry.
    assert "TAX" not in {f["feature_type_id"] for f in feats}
    assert hierarchy_members(feats, tax[1]) == tax


def test_resolve_feature_by_title_or_id(wmb):
    feats = list_features(FakeClient({}), wmb)
    assert resolve_feature(feats, "subclass")["feature_type_id"] == "SUBC"
    assert resolve_feature(feats, "ROI")["title"] == "Dissection Region"
    with pytest.raises(AbcError, match=r"Features: .*Subclass"):
        resolve_feature(feats, "Supertype")


def test_where_ors_within_a_feature_and_ands_across(wmb):
    feats = list_features(FakeClient({}), wmb)
    filters, echo = build_filters(feats, ["Subclass=a", "Sex=F", "Subclass=b"])
    assert [[f["value"] for f in g] for g in filters] == [["a", "b"], ["F"]]
    assert all(f["type"] == "METADATA" and f["operator"] == "EQ" for g in filters for f in g)
    assert len(echo) == 3


def test_where_value_may_contain_an_equals_sign(wmb):
    feats = list_features(FakeClient({}), wmb)
    filters, _ = build_filters(feats, ["Subclass=x=y"])
    assert filters[0][0]["value"] == "x=y"


@pytest.mark.parametrize("bad", ["Subclass", "Subclass="])
def test_where_needs_feature_and_value(wmb, bad):
    feats = list_features(FakeClient({}), wmb)
    with pytest.raises(AbcError, match="FEATURE=VALUE"):
        build_filters(feats, [bad])
