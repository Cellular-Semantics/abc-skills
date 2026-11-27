from abc_client.datasets import list_features, resolve_feature
from abc_client.expression import detection, resolve_genes
from conftest import FakeClient

GENES = [{"symbol": "Slc6a5", "index": 6512, "min": 2.9, "max": 11.5, "version": "v0"},
         {"symbol": "Gad2", "index": 27289, "min": 2.7, "max": 13.0, "version": "v0"},
         {"symbol": "GAD2", "index": 1, "min": 1.0, "max": 2.0, "version": "v0"}]


def test_gene_lookup_filters_on_version(wmb):
    c = FakeClient({"genes": {"cellGenes": {"nodes": GENES[:1]}}})
    resolve_genes(c, wmb, ["Slc6a5"])
    where = c.calls[0][1]["where"]["and"]
    assert {"version": {"eq": "v0"}} in where
    assert {"dataCollectionId": {"eq": "AP8JNN5LYABGVMGKY1B"}} in where


def test_exact_case_wins_and_misses_are_reported(wmb):
    c = FakeClient({"genes": {"cellGenes": {"nodes": GENES}}})
    found, missing = resolve_genes(c, wmb, ["Gad2", "SLC6A5", "Lrmp"])
    assert found["Gad2"]["index"] == 27289
    assert found["SLC6A5"]["symbol"] == "Slc6a5"
    assert missing == ["Lrmp"]


def counts_handler(totals, expressing):
    """cellCounts: totals when no gene filter is present, else per-gene hits."""
    def handle(v):
        gene = [f for g in v["filters"] for f in g if f["type"] == "GENE"]
        src = expressing[gene[0]["field"]] if gene else totals
        return {"cellCounts": [
            {"properties": [{"property": p, "value": val} for p, val in zip(v["groupBy"], key, strict=True)],
             "count": n} for key, n in src.items()]}
    return handle


def test_detection_fraction_and_absent_groups(wmb):
    c = FakeClient({"cellCounts": counts_handler(
        {("309 CB PLI Gly-Gaba",): 4471, ("001 CLA-EPd-CTX Car3 Glut",): 30090},
        {"6512": {("309 CB PLI Gly-Gaba",): 1098}})})
    feats = list_features(c, wmb)
    rows = detection(c, wmb, resolve_feature(feats, "Subclass"), {"Slc6a5": GENES[0]}, [])
    by = {r["cell_type"]: r for r in rows}
    assert by["309 CB PLI Gly-Gaba"]["pct_detected"] == 24.56
    # Not in the server's answer means no expressing cells, not a missing row.
    assert by["001 CLA-EPd-CTX Car3 Glut"]["n_detected"] == 0
    assert by["001 CLA-EPd-CTX Car3 Glut"]["n_cells"] == 30090


def test_one_call_per_gene_plus_one(wmb):
    c = FakeClient({"cellCounts": counts_handler({("a",): 10},
                                                 {"6512": {("a",): 1}, "27289": {("a",): 2}})})
    feats = list_features(c, wmb)
    detection(c, wmb, resolve_feature(feats, "Subclass"),
              {"Slc6a5": GENES[0], "Gad2": GENES[1]}, [])
    assert c.ops().count("cellCounts") == 3


def test_gene_filter_spans_threshold_to_above_max(wmb):
    c = FakeClient({"cellCounts": counts_handler({("a",): 10}, {"6512": {}})})
    feats = list_features(c, wmb)
    detection(c, wmb, resolve_feature(feats, "Subclass"), {"Slc6a5": GENES[0]},
              [[{"type": "METADATA", "field": "SEX", "operator": "EQ", "value": "F"}]],
              min_expression=1.5)
    filters = c.calls[-1][1]["filters"]
    assert filters[0][0]["field"] == "SEX"  # the caller's filters are kept
    assert filters[1] == [{"type": "GENE", "field": "6512", "operator": "BETWEEN",
                           "value": "[1.5,12.5]"}]


def test_split_rows_and_cell_type_trim(wmb):
    totals = {("D1", "Human"): 100, ("D1", "Macaque"): 50, ("D2", "Human"): 70}
    c = FakeClient({"cellCounts": counts_handler(totals, {"6512": {("D1", "Human"): 80}})})
    feats = list_features(c, wmb)
    rows = detection(c, wmb, resolve_feature(feats, "Subclass"), {"Slc6a5": GENES[0]}, [],
                     split_by=resolve_feature(feats, "Sex"), cell_types=["D1"])
    assert {(r["group_by"], r["group_value"], r["pct_detected"]) for r in rows} == {
        ("Sex", "Human", 80.0), ("Sex", "Macaque", 0.0)}
