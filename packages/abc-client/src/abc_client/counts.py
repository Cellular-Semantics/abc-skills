"""Cell counts, grouped by any categorical features and filtered by others.

One server call however many groups come back: the server aggregates.
"""
from __future__ import annotations

from . import queries
from .datasets import dataset_filter


def cell_counts(client, ds: dict, group_by: list[dict], filters: list) -> list[dict]:
    """Rows of {<feature title>: value, ..., "n_cells": count}, largest first.

    `group_by` holds feature records (datasets.list_features); `filters` is the
    server-shaped list from datasets.build_filters.
    """
    ids = [f["feature_type_id"] for f in group_by]
    titles = {f["feature_type_id"]: f["title"] for f in group_by}
    data = client.call("cellCounts", {"datasetFilter": dataset_filter(ds), "filters": filters,
                                      "groupBy": ids}, queries.CELL_COUNTS)
    rows = []
    for r in data["cellCounts"]:
        row = {titles.get(p["property"], p["property"]): p["value"] for p in r["properties"]}
        row["n_cells"] = r["count"]
        rows.append(row)
    rows.sort(key=lambda r: -r["n_cells"])
    return rows
