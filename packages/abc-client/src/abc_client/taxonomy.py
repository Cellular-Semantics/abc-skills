"""Taxonomy trees, taxon records and marker genes.

Two views of one taxonomy meet here, and `referenceId` joins them:

- a dataset's *cell properties*: the values cells carry at each level, with a
  parent link and a display colour. Scoped to one dataset and version.
- the *taxon* records: accession id (e.g. CS20230722_SUBC_309), level name,
  taxonomy name, parents, and marker gene sets. Global, not per dataset.

A value's referenceId in the first is the taxon's referenceId in the second.
Some taxonomies use the accession id as the referenceId (the basal ganglia
consensus taxonomy); others use opaque ids (whole mouse brain). Never assume
which -- join on referenceId.
"""
from __future__ import annotations

from . import queries
from .datasets import hierarchy_members

PAGE = 5000
#: Ids per `in:` filter. The server accepts more; this keeps request bodies modest.
CHUNK = 200
#: Rows per page of the offset-paged taxon queries. Without an explicit `take`
#: the server returns 50 rows and says nothing about the rest.
TAKE = 1000

TAXON_FIELDS = ["name", "accession_id", "reference_id", "level", "taxonomy",
                "parent", "parent_accession_id", "grandparent", "grandparent_accession_id"]


def feature_values(client, ds: dict, feature_type_ids: list[str]) -> list[dict]:
    """Every value of the given feature types in this dataset, paged."""
    out, after = [], None
    while True:
        page = client.call("cellProperties", {
            "datasetId": ds["dataset_id"], "version": ds["version"],
            "featureTypeIds": feature_type_ids, "first": PAGE, "after": after},
            queries.CELL_PROPERTIES)["cellProperties"]
        for n in page["nodes"]:
            v = n["featureTypeValueIndex"]
            out.append({"feature_type_id": v["featureType"]["referenceId"],
                        "value": v["value"], "reference_id": v["referenceId"],
                        "parent_reference_id": v["parentReferenceId"],
                        "color": n.get("color")})
        if not page["pageInfo"]["hasNextPage"]:
            return out
        after = page["pageInfo"]["endCursor"]


def taxonomy_table(client, ds: dict, features: list[dict], level: dict) -> list[dict]:
    """One row per value at `level`, with its parent's value resolved.

    Fetches every level of the hierarchy (one paged call) so parents can be
    named; the parent of a root-level value is empty.
    """
    members = hierarchy_members(features, level)
    values = feature_values(client, ds, [m["feature_type_id"] for m in members])
    by_ref = {v["reference_id"]: v for v in values}
    rows = []
    for v in values:
        if v["feature_type_id"] != level["feature_type_id"]:
            continue
        parent = by_ref.get(v["parent_reference_id"] or "")
        rows.append({"level": level["title"], "value": v["value"],
                     "reference_id": v["reference_id"],
                     "parent_value": parent["value"] if parent else None,
                     "parent_reference_id": v["parent_reference_id"],
                     "color": v["color"]})
    return rows


def _chunks(items: list):
    n = CHUNK
    for i in range(0, len(items), n):
        yield items[i:i + n]


def _offset_paged(client, op: str, variables: dict, query: str, field: str) -> list[dict]:
    """Every row of an offset-paged list, fetched `TAKE` at a time."""
    out, skip = [], 0
    while True:
        page = client.call(op, {**variables, "skip": skip, "take": TAKE}, query)[field]
        out += page
        if len(page) < TAKE:
            return out
        skip += TAKE


def _taxon_row(t: dict) -> dict:
    p = t.get("parent") or {}
    gp = p.get("parent") or {}
    return {"name": t["name"], "accession_id": t["accessionId"],
            "reference_id": t["referenceId"],
            "level": (t.get("cellTypeSet") or {}).get("name"),
            "taxonomy": (t.get("cellTypeTaxonomy") or {}).get("name"),
            "parent": p.get("name"), "parent_accession_id": p.get("accessionId"),
            "grandparent": gp.get("name"), "grandparent_accession_id": gp.get("accessionId")}


def taxa_by_reference(client, reference_ids: list[str]) -> list[dict]:
    out = []
    for chunk in _chunks(list(dict.fromkeys(reference_ids))):
        rows = _offset_paged(client, "taxonInfo", {"where": {"referenceId": {"in": chunk}}},
                             queries.TAXON_INFO, "taxonInfo")
        out += [_taxon_row(t) for t in rows]
    return out


def taxa_by_name(client, names: list[str], taxonomy: str | None = None) -> list[dict]:
    """Taxon records by exact name.

    A name can match in several taxonomies, and the same taxon can be listed
    under two taxonomy names (the basal ganglia atlas appears as both its
    consensus taxonomy and its cell type atlas). Every match is returned;
    `taxonomy` narrows by substring of the taxonomy name.
    """
    where: dict = {"name": {"in": names}}
    if taxonomy:
        where = {"and": [where, {"cellTypeTaxonomy": {"name": {"contains": taxonomy}}}]}
    rows = _offset_paged(client, "taxonInfo", {"where": where}, queries.TAXON_INFO, "taxonInfo")
    return [_taxon_row(t) for t in rows]


def markers(client, reference_ids: list[str]) -> dict[str, dict[str, list[str]]]:
    """referenceId -> {marker set title: genes in the published order}.

    Taxa with no marker sets are absent from the result, not present and empty.
    """
    out: dict[str, dict[str, list[str]]] = {}
    for chunk in _chunks(list(dict.fromkeys(reference_ids))):
        sets = _offset_paged(client, "markerGenes", {"referenceIds": chunk}, queries.MARKERS,
                             "taxonMarkerGeneAssociationInfo")
        for s in sets:
            genes = [g["name"] for g in sorted(s["markerGeneSet"], key=lambda g: g["ordinal"])]
            out.setdefault(s["cellTypeTaxon"]["referenceId"], {})[s["shortTitle"]] = genes
    return out
