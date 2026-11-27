"""Per-cell-type detection of named genes, aggregated server-side.

The approach, and why it is cheap: the server stores only nonzero expression,
and `cellCounts` accepts a gene filter. So, per gene, one call counts the cells
with the gene in [threshold, max] grouped by the cell-type level -- every cell
type at once -- and one call per run counts all cells per cell type. The
fraction is the first over the second. No per-cell data is transferred.

Verified against `cellRangeCounts` histograms on the whole mouse brain: Slc6a5
in 309 CB PLI Gly-Gaba gives 1,098 expressing of 4,471 by both routes.
"""
from __future__ import annotations

from . import queries
from .counts import cell_counts

ROW_FIELDS = ["cell_type", "group_by", "group_value", "gene", "n_cells",
              "n_detected", "pct_detected"]


def resolve_genes(client, ds: dict, symbols: list[str]) -> tuple[dict, list[str]]:
    """symbol -> {symbol, index, min, max} for this dataset's version; and the misses.

    The gene *index* is the column the server filters on, and it differs
    between versions of one data collection (DRD1 is 4838 in v0 of the basal
    ganglia collection and 13649 in v3). The version filter is therefore not
    optional. Symbols match case-insensitively, preferring an exact-case hit,
    because mouse and human symbols differ only in case.
    """
    where = {"and": [{"dataCollectionId": {"eq": ds["collection_id"]}},
                     {"version": {"eq": ds["version"]}},
                     {"or": [{"symbol": {"eqInsensitive": s}} for s in symbols]}]}
    nodes = client.call("genes", {"where": where}, queries.GENES)["cellGenes"]["nodes"]
    found, missing = {}, []
    for s in symbols:
        hits = [n for n in nodes if n["symbol"].casefold() == s.casefold()]
        exact = [n for n in hits if n["symbol"] == s]
        pick = (exact or hits or [None])[0]
        if pick is None:
            missing.append(s)
        else:
            found[s] = pick
    return found, missing


def _key(row: dict, level_title: str, split_title: str | None):
    return (row.get(level_title), row.get(split_title) if split_title else None)


def detection(client, ds: dict, level: dict, genes: dict, filters: list,
              split_by: dict | None = None, min_expression: float = 0.0,
              cell_types: list[str] | None = None) -> list[dict]:
    """Rows of (cell type[, split value], gene) -> n_cells, n_detected, pct_detected.

    With `split_by`, every row is per (cell type, split value) and carries
    group_by/group_value; without it those are empty. `cell_types` trims the
    output only.
    """
    group = [level] + ([split_by] if split_by else [])
    lt, st = level["title"], split_by["title"] if split_by else None
    totals = {_key(r, lt, st): r["n_cells"] for r in cell_counts(client, ds, group, filters)}
    rows = []
    for g in genes.values():
        gene_filter = [{"type": "GENE", "field": str(g["index"]), "operator": "BETWEEN",
                        "value": f"[{min_expression},{g['max'] + 1}]"}]
        hits = {_key(r, lt, st): r["n_cells"]
                for r in cell_counts(client, ds, group, [*filters, gene_filter])}
        for key, n in totals.items():
            if cell_types and key[0] not in cell_types:
                continue
            k = hits.get(key, 0)
            rows.append({"cell_type": key[0], "group_by": st or "",
                         "group_value": key[1] if st else "", "gene": g["symbol"],
                         "n_cells": n, "n_detected": k,
                         "pct_detected": round(100 * k / n, 2) if n else None})
    rows.sort(key=lambda r: (r["gene"], -(r["pct_detected"] or 0)))
    return rows
