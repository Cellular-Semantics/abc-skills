"""Smoke tests against the real ABC Atlas API. Excluded from CI (-m 'not live').

The endpoint is undocumented and introspection is off, so the offline suite
cannot tell whether a query body still matches the server. Only a real request
finds that out. The pinned numbers were read on 2026-11-27; an upstream data
release can move them, and that is worth knowing too.

    pytest -m live
"""
import pytest

from abc_client.counts import cell_counts
from abc_client.datasets import list_features, resolve_dataset, resolve_feature
from abc_client.expression import detection, resolve_genes
from abc_client.taxonomy import markers, taxa_by_name, taxa_by_reference, taxonomy_table
from abc_client.transport import GraphQLClient

pytestmark = pytest.mark.live

WMB = "10x scRNAseq whole brain"
BG = "HMBA-10XMultiome-BG-Cross-Species"


@pytest.fixture(scope="module")
def client():
    return GraphQLClient()


@pytest.fixture(scope="module")
def wmb(client):
    ds = resolve_dataset(client, WMB)
    return ds, list_features(client, ds)


def test_wmb_total_cells(client, wmb):
    ds, _ = wmb
    assert cell_counts(client, ds, [], [])[0]["n_cells"] == 4_042_976


def test_every_subclass_joins_to_a_taxon(client, wmb):
    """Guards the 50-row default page: 338 values, all with taxon records."""
    ds, feats = wmb
    rows = taxonomy_table(client, ds, feats, resolve_feature(feats, "Subclass"))
    assert len(rows) == 338
    taxa = taxa_by_reference(client, [r["reference_id"] for r in rows])
    assert len({t["reference_id"] for t in taxa}) == 338


def test_subclass_309_markers(client):
    (t,) = taxa_by_name(client, ["309 CB PLI Gly-Gaba"])
    assert t["accession_id"] == "CS20230722_SUBC_309"
    assert markers(client, [t["reference_id"]])[t["reference_id"]]["subclass"][:2] == [
        "Bmp6", "Slc6a5"]


def test_slc6a5_detection_in_309(client, wmb):
    ds, feats = wmb
    genes, missing = resolve_genes(client, ds, ["Slc6a5"])
    assert not missing
    rows = detection(client, ds, resolve_feature(feats, "Subclass"), genes, [],
                     cell_types=["309 CB PLI Gly-Gaba"])
    assert (rows[0]["n_detected"], rows[0]["n_cells"]) == (1098, 4471)


def test_bg_dataset_is_not_on_v0(client):
    """Gene indexes are per version: DRD1 is 4838 in v0, 13649 from v2."""
    ds = resolve_dataset(client, BG)
    assert ds["version"] != "v0"
    genes, _ = resolve_genes(client, ds, ["DRD1"])
    assert genes["DRD1"]["index"] == 13649
