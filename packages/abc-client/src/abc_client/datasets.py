"""Datasets and their feature types: the ids every other call needs.

An ABC Atlas dataset is addressed by three ids at once -- its own referenceId,
its data collection's referenceId, and a version string -- and every cell query
needs all three. Versions differ between datasets (v0 to v5 at the time of
writing) and gene indexes differ between versions, so the version is always
read from the server, never assumed.
"""
from __future__ import annotations

from . import queries
from .errors import AbcError

DATASET_FIELDS = ["dataset_id", "collection_id", "project_id", "version", "short_title", "title"]
FEATURE_FIELDS = ["feature_type_id", "title", "kind", "hierarchy_id", "hierarchy_title", "level"]


def list_datasets(client) -> list[dict]:
    nodes = client.call("datasets", {}, queries.DATASETS)["bkpDatasets"]["nodes"]
    return [{"dataset_id": n["referenceId"],
             "collection_id": n["dataCollectionReferenceId"],
             "project_id": n.get("projectReferenceId"),
             "version": n["version"],
             "short_title": n.get("shortTitle"),
             "title": n.get("title")} for n in nodes]


def resolve_dataset(client, ident: str, datasets: list[dict] | None = None) -> dict:
    """A dataset by referenceId, or by short title (case-insensitive, exact)."""
    datasets = datasets if datasets is not None else list_datasets(client)
    for d in datasets:
        if d["dataset_id"] == ident:
            return d
    hits = [d for d in datasets if (d["short_title"] or "").casefold() == ident.casefold()]
    if len(hits) == 1:
        return hits[0]
    if len(hits) > 1:
        raise AbcError(f"{ident!r} names {len(hits)} datasets; use a dataset id: "
                       + ", ".join(d["dataset_id"] for d in hits))
    raise AbcError(f"No dataset {ident!r}. Run `abc-atlas datasets` to list them.")


def dataset_filter(ds: dict) -> dict:
    return {"dataCollectionReferenceId": ds["collection_id"],
            "datasetReferenceId": ds["dataset_id"], "version": ds["version"]}


def list_features(client, ds: dict) -> list[dict]:
    """Every queryable feature type of a dataset, hierarchies flattened.

    A HIERARCHICAL display feature (a taxonomy, the CCF anatomy tree) is a
    grouping, not something cells carry; its members are. Members are listed
    root-first, with `level` counting from 0 at the root.
    """
    data = client.call("displayFeatures", {"datasetId": ds["dataset_id"]},
                       queries.DISPLAY_FEATURES)["getDisplayProperty"]
    out = []
    for f in (data or {}).get("displayFeatures") or []:
        ft = f["featureType"]
        if f["type"] == "HIERARCHICAL":
            members = sorted(f.get("featureSet") or [], key=lambda m: m["priorityOrder"])
            for level, m in enumerate(members):
                out.append({"feature_type_id": m["featureType"]["referenceId"],
                            "title": m["featureType"]["title"], "kind": "CATEGORICAL",
                            "hierarchy_id": ft["referenceId"], "hierarchy_title": ft["title"],
                            "level": level})
        else:
            out.append({"feature_type_id": ft["referenceId"], "title": ft["title"],
                        "kind": f["type"], "hierarchy_id": None, "hierarchy_title": None,
                        "level": None})
    return out


def resolve_feature(features: list[dict], ident: str) -> dict:
    """A feature type by id, or by title (case-insensitive, exact)."""
    for f in features:
        if f["feature_type_id"] == ident:
            return f
    hits = [f for f in features if f["title"].casefold() == ident.casefold()]
    if len(hits) == 1:
        return hits[0]
    names = ", ".join(sorted({f["title"] for f in features}))
    if hits:
        raise AbcError(f"{ident!r} is ambiguous here; use one of these ids: "
                       + ", ".join(f'{f["feature_type_id"]} ({f["hierarchy_title"]})'
                                   for f in hits))
    raise AbcError(f"No feature {ident!r} in this dataset. Features: {names}")


def hierarchy_members(features: list[dict], feature: dict) -> list[dict]:
    """The levels of the hierarchy `feature` belongs to, root-first."""
    if feature["hierarchy_id"] is None:
        return [feature]
    return [f for f in features if f["hierarchy_id"] == feature["hierarchy_id"]]


def build_filters(features: list[dict], where: list[str] | None) -> tuple[list, list[dict]]:
    """`FEATURE=VALUE` strings -> the server's filter shape, and a readable echo.

    The server takes a list of OR-groups that are ANDed together. Repeating a
    feature ORs its values (`Subclass=a`, `Subclass=b` means either); different
    features AND.
    """
    groups: dict[str, list[dict]] = {}
    echo = []
    for item in where or []:
        name, sep, value = item.partition("=")
        if not sep or not value:
            raise AbcError(f"--where takes FEATURE=VALUE, got {item!r}")
        f = resolve_feature(features, name.strip())
        groups.setdefault(f["feature_type_id"], []).append(
            {"type": "METADATA", "field": f["feature_type_id"], "operator": "EQ",
             "value": value.strip()})
        echo.append({"feature_type_id": f["feature_type_id"], "title": f["title"],
                     "value": value.strip()})
    return list(groups.values()), echo
