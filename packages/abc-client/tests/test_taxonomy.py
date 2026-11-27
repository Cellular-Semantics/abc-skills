from abc_client import taxonomy
from abc_client.datasets import list_features, resolve_feature
from abc_client.taxonomy import feature_values, markers, taxa_by_name, taxa_by_reference
from conftest import VALUES, FakeClient


def cell_properties(variables):
    wanted = set(variables["featureTypeIds"])
    nodes = [v for v in VALUES if v["featureTypeValueIndex"]["featureType"]["referenceId"] in wanted]
    return {"cellProperties": {"nodes": nodes,
                               "pageInfo": {"hasNextPage": False, "endCursor": None}}}


def test_values_page_by_cursor(wmb):
    pages = iter([
        {"cellProperties": {"nodes": VALUES[:2], "pageInfo": {"hasNextPage": True, "endCursor": "c1"}}},
        {"cellProperties": {"nodes": VALUES[2:], "pageInfo": {"hasNextPage": False, "endCursor": None}}},
    ])
    c = FakeClient({"cellProperties": lambda v: next(pages)})
    assert len(feature_values(c, wmb, ["CLAS", "SUBC"])) == 4
    assert [v["after"] for _, v in c.calls] == [None, "c1"]
    assert all(v["version"] == "v0" for _, v in c.calls)


def test_taxonomy_table_names_parents(wmb):
    c = FakeClient({"cellProperties": cell_properties})
    feats = list_features(c, wmb)
    rows = taxonomy.taxonomy_table(c, wmb, feats, resolve_feature(feats, "Subclass"))
    assert {r["value"]: r["parent_value"] for r in rows} == {
        "309 CB PLI Gly-Gaba": "28 CB GABA", "001 CLA-EPd-CTX Car3 Glut": "01 IT-ET Glut"}
    # Every level was fetched in one call, so parents could be resolved.
    assert c.calls[-1][1]["featureTypeIds"] == ["CLAS", "SUBC"]


def test_root_level_has_no_parent(wmb):
    c = FakeClient({"cellProperties": cell_properties})
    feats = list_features(c, wmb)
    rows = taxonomy.taxonomy_table(c, wmb, feats, resolve_feature(feats, "Class"))
    assert {r["parent_value"] for r in rows} == {None}


def taxon(ref, name="t"):
    return {"name": name, "accessionId": f"ACC_{ref}", "referenceId": ref,
            "cellTypeSet": {"name": "subclass"}, "cellTypeTaxonomy": {"name": "AIT21"},
            "parent": {"name": "p", "accessionId": "PA", "parent": None}}


def test_offset_paging_continues_past_a_full_page(monkeypatch):
    """The server returns 50 rows when `take` is omitted and never says there are
    more. A full page must always trigger another request."""
    monkeypatch.setattr(taxonomy, "TAKE", 2)
    rows = [taxon(f"R{i}") for i in range(5)]
    c = FakeClient({"taxonInfo": lambda v: {"taxonInfo": rows[v["skip"]:v["skip"] + v["take"]]}})
    out = taxa_by_reference(c, [f"R{i}" for i in range(5)])
    assert [r["reference_id"] for r in out] == [f"R{i}" for i in range(5)]
    assert [v["skip"] for _, v in c.calls] == [0, 2, 4]


def test_reference_ids_are_chunked(monkeypatch):
    monkeypatch.setattr(taxonomy, "CHUNK", 2)
    c = FakeClient({"taxonInfo": lambda v: {"taxonInfo": [
        taxon(r) for r in v["where"]["referenceId"]["in"]]}})
    out = taxa_by_reference(c, ["A", "B", "C", "A"])
    assert [r["reference_id"] for r in out] == ["A", "B", "C"]
    assert len(c.calls) == 2


def test_taxon_row_shape():
    c = FakeClient({"taxonInfo": {"taxonInfo": [taxon("R1", "309 CB PLI Gly-Gaba")]}})
    (row,) = taxa_by_name(c, ["309 CB PLI Gly-Gaba"])
    assert row == {"name": "309 CB PLI Gly-Gaba", "accession_id": "ACC_R1", "reference_id": "R1",
                   "level": "subclass", "taxonomy": "AIT21", "parent": "p",
                   "parent_accession_id": "PA", "grandparent": None,
                   "grandparent_accession_id": None}


def test_taxonomy_filter_narrows_by_name():
    c = FakeClient({"taxonInfo": {"taxonInfo": []}})
    taxa_by_name(c, ["x"], taxonomy="Basal")
    where = c.calls[0][1]["where"]
    assert where["and"][1] == {"cellTypeTaxonomy": {"name": {"contains": "Basal"}}}


def test_markers_keep_published_order_and_group_by_taxon():
    sets = [{"shortTitle": "subclass", "cellTypeTaxon": {"referenceId": "R1", "name": "a"},
             "markerGeneSet": [{"name": "Slc6a5", "ordinal": 1}, {"name": "Bmp6", "ordinal": 0}]},
            {"shortTitle": "subclass (transcription factors)",
             "cellTypeTaxon": {"referenceId": "R1", "name": "a"},
             "markerGeneSet": [{"name": "Pax2", "ordinal": 0}]}]
    c = FakeClient({"markerGenes": {"taxonMarkerGeneAssociationInfo": sets}})
    assert markers(c, ["R1", "R2"]) == {"R1": {
        "subclass": ["Bmp6", "Slc6a5"], "subclass (transcription factors)": ["Pax2"]}}
