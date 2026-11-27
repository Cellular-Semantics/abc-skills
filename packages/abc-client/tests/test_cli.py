"""End-to-end CLI tests. The JSON on stdout is the contract skills depend on, so
its top-level keys and row fields are pinned here."""
import json

import pytest

from abc_client import cli
from conftest import FakeClient
from test_expression import GENES, counts_handler
from test_taxonomy import cell_properties


@pytest.fixture
def stub(monkeypatch):
    def install(handlers):
        client = FakeClient(handlers)
        monkeypatch.setattr(cli, "GraphQLClient", lambda **kw: client)
        return client
    return install


def run(capsys, argv):
    assert cli.main(argv) == 0
    return json.loads(capsys.readouterr().out)


def test_datasets(capsys, stub):
    stub({})
    out = run(capsys, ["datasets"])
    assert set(out) == {"n_datasets", "datasets"}
    assert set(out["datasets"][0]) == {"dataset_id", "collection_id", "project_id", "version",
                                       "short_title", "title"}


def test_taxonomy_with_counts(capsys, stub):
    stub({"cellProperties": cell_properties,
          "cellCounts": counts_handler({("309 CB PLI Gly-Gaba",): 4471}, {})})
    out = run(capsys, ["taxonomy", "Q1NCWWPG6FZ0DNIXJBQ", "--level", "Subclass", "--counts"])
    assert set(out) == {"dataset", "level", "n_values", "values"}
    row = next(r for r in out["values"] if r["value"] == "309 CB PLI Gly-Gaba")
    assert row["n_cells"] == 4471 and row["parent_value"] == "28 CB GABA"
    other = next(r for r in out["values"] if r["value"] != "309 CB PLI Gly-Gaba")
    assert other["n_cells"] == 0


def test_expression_contract(capsys, stub):
    stub({"genes": {"cellGenes": {"nodes": GENES[:1]}},
          "cellCounts": counts_handler({("a",): 10}, {"6512": {("a",): 4}})})
    out = run(capsys, ["expression", "Q1NCWWPG6FZ0DNIXJBQ", "--level", "Subclass",
                       "--genes", "Slc6a5", "Nope"])
    assert set(out) == {"dataset", "level", "split_by", "where", "min_expression", "genes",
                        "missing_genes", "n_rows", "rows"}
    assert out["missing_genes"] == ["Nope"]
    assert out["rows"] == [{"cell_type": "a", "group_by": "", "group_value": "", "gene": "Slc6a5",
                            "n_cells": 10, "n_detected": 4, "pct_detected": 40.0}]


def test_counts_echoes_filters(capsys, stub):
    stub({"cellCounts": counts_handler({("CB",): 7}, {})})
    out = run(capsys, ["counts", "Q1NCWWPG6FZ0DNIXJBQ", "--group-by", "Dissection Region",
                       "--where", "Subclass=309 CB PLI Gly-Gaba"])
    assert out["rows"] == [{"Dissection Region": "CB", "n_cells": 7}]
    assert out["where"] == [{"feature_type_id": "SUBC", "title": "Subclass",
                             "value": "309 CB PLI Gly-Gaba"}]


def test_errors_go_to_stderr_with_status_1(capsys, stub):
    stub({})
    assert cli.main(["features", "no-such-dataset"]) == 1
    err = capsys.readouterr()
    assert err.out == "" and "No dataset" in err.err
