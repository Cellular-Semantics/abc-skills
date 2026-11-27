"""The `abc-atlas` command line: the supported interface to this package.

Two output channels, kept strictly apart:

  stdout  the result, as JSON by default (`--format text` for a human summary).
  stderr  progress, warnings, retries. Always safe to ignore or discard.
"""
from __future__ import annotations

import argparse
import sys

from . import __version__
from .counts import cell_counts
from .datasets import (
    DATASET_FIELDS,
    FEATURE_FIELDS,
    build_filters,
    list_datasets,
    list_features,
    resolve_dataset,
    resolve_feature,
)
from .errors import AbcError
from .expression import ROW_FIELDS as EXPR_FIELDS
from .expression import detection, resolve_genes
from .links import classify, strings_in_link
from .output import emit_json, write_csv
from .taxonomy import TAXON_FIELDS, markers, taxa_by_name, taxa_by_reference, taxonomy_table
from .transport import GraphQLClient


def _log(msg: str) -> None:
    print(msg, file=sys.stderr)


def _client(args) -> GraphQLClient:
    return GraphQLClient(min_interval=args.delay, log=_log)


def _common(ap: argparse.ArgumentParser, dataset: bool = True) -> None:
    if dataset:
        ap.add_argument("dataset", help="Dataset id (e.g. Q1NCWWPG6FZ0DNIXJBQ) or its exact "
                                        "short title (e.g. '10x scRNAseq whole brain')")
    ap.add_argument("--delay", type=float, default=0.25, metavar="SECONDS",
                    help="Minimum gap between API calls (default 0.25). Requests are "
                         "always serial; this spaces them out further.")
    ap.add_argument("--format", default="json", choices=["json", "text"],
                    help="stdout format (default json)")
    ap.add_argument("--csv", metavar="FILE", help="Also write the rows as CSV")


def _dataset(client, args) -> tuple[dict, list[dict]]:
    ds = resolve_dataset(client, args.dataset)
    _log(f'Dataset {ds["dataset_id"]} "{ds["short_title"]}" '
         f'(collection {ds["collection_id"]}, {ds["version"]})')
    return ds, list_features(client, ds)


def _text_rows(rows: list[dict], fields: list[str]) -> None:
    for r in rows:
        print("\t".join("" if r.get(f) is None else str(r.get(f)) for f in fields))


# --- datasets / features ---------------------------------------------------

def cmd_datasets(args) -> int:
    rows = list_datasets(_client(args))
    if args.csv:
        write_csv(args.csv, DATASET_FIELDS, rows)
    if args.format == "json":
        emit_json({"n_datasets": len(rows), "datasets": rows})
    else:
        for r in rows:
            print(f'{r["dataset_id"]:28s} {r["version"]:4s} {r["short_title"]}')
    return 0


def cmd_features(args) -> int:
    client = _client(args)
    ds, feats = _dataset(client, args)
    if args.csv:
        write_csv(args.csv, FEATURE_FIELDS, feats)
    if args.format == "json":
        emit_json({"dataset": ds, "n_features": len(feats), "features": feats})
    else:
        for f in feats:
            where = f' [{f["hierarchy_title"]} level {f["level"]}]' if f["hierarchy_id"] else ""
            print(f'{f["feature_type_id"]:22s} {f["kind"]:12s} {f["title"]}{where}')
    return 0


# --- link ------------------------------------------------------------------

def cmd_link(args) -> int:
    client = _client(args)
    strings = strings_in_link(args.url)
    datasets = list_datasets(client)
    ids = {d["dataset_id"] for d in datasets}
    feats = {s: list_features(client, next(d for d in datasets if d["dataset_id"] == s))
             for s in dict.fromkeys(strings) if s in ids}
    out = classify(strings, datasets, feats)
    if args.format == "json":
        emit_json(out)
    else:
        for d in out["datasets"]:
            print(f'dataset  {d["dataset_id"]}  {d["version"]}  {d["short_title"]}')
        for f in out["feature_types"]:
            print(f'feature  {f["feature_type_id"]}  {f["title"]}')
        for v in out["values"]:
            print(f"value    {v}")
    return 0


# --- taxonomy / taxon ------------------------------------------------------

def cmd_taxonomy(args) -> int:
    client = _client(args)
    ds, feats = _dataset(client, args)
    level = resolve_feature(feats, args.level)
    rows = taxonomy_table(client, ds, feats, level)
    _log(f'{len(rows)} values at "{level["title"]}"')
    if args.counts:
        n = {r[level["title"]]: r["n_cells"] for r in cell_counts(client, ds, [level], [])}
        for r in rows:
            r["n_cells"] = n.get(r["value"], 0)
    if args.taxa or args.markers:
        refs = [r["reference_id"] for r in rows]
        by_ref = {t["reference_id"]: t for t in taxa_by_reference(client, refs)}
        mk = markers(client, refs) if args.markers else {}
        for r in rows:
            t = by_ref.get(r["reference_id"]) or {}
            r["accession_id"] = t.get("accession_id")
            r["taxonomy"] = t.get("taxonomy")
            if args.markers:
                r["markers"] = mk.get(r["reference_id"], {})
        if not by_ref:
            _log("  no taxon records match this level's values")
    fields = ["level", "value", "reference_id", "parent_value", "parent_reference_id",
              "color", "n_cells", "accession_id", "taxonomy"]
    if args.csv:
        write_csv(args.csv, fields + (["markers"] if args.markers else []),
                  [{**r, "markers": "; ".join(f"{k}: {','.join(v)}"
                                              for k, v in (r.get("markers") or {}).items())}
                   for r in rows])
    if args.format == "json":
        emit_json({"dataset": ds, "level": level, "n_values": len(rows), "values": rows})
    else:
        _text_rows(rows, ["value", "parent_value", "n_cells", "accession_id"])
    return 0


def cmd_taxon(args) -> int:
    client = _client(args)
    rows = taxa_by_name(client, args.names, args.taxonomy)
    missing = sorted(set(args.names) - {r["name"] for r in rows})
    if not args.no_markers and rows:
        mk = markers(client, [r["reference_id"] for r in rows])
        for r in rows:
            r["markers"] = mk.get(r["reference_id"], {})
    if args.csv:
        write_csv(args.csv, TAXON_FIELDS, rows)
    if args.format == "json":
        emit_json({"n_taxa": len(rows), "missing": missing, "taxa": rows})
    else:
        for r in rows:
            print(f'{r["accession_id"]:24s} {r["level"] or "":10s} {r["name"]}  '
                  f'<- {r["parent"] or "-"}  [{r["taxonomy"]}]')
            for title, genes in (r.get("markers") or {}).items():
                print(f'    {title}: {", ".join(genes)}')
        for m in missing:
            _log(f"no taxon named {m!r}")
    return 0


# --- counts / expression ---------------------------------------------------

def cmd_counts(args) -> int:
    client = _client(args)
    ds, feats = _dataset(client, args)
    group = [resolve_feature(feats, g) for g in args.group_by or []]
    filters, echo = build_filters(feats, args.where)
    rows = cell_counts(client, ds, group, filters)
    fields = [f["title"] for f in group] + ["n_cells"]
    if args.csv:
        write_csv(args.csv, fields, rows)
    if args.format == "json":
        emit_json({"dataset": ds, "group_by": group, "where": echo,
                   "n_rows": len(rows), "rows": rows})
    else:
        _text_rows(rows, fields)
    return 0


def cmd_expression(args) -> int:
    client = _client(args)
    ds, feats = _dataset(client, args)
    level = resolve_feature(feats, args.level)
    split = resolve_feature(feats, args.split_by) if args.split_by else None
    filters, echo = build_filters(feats, args.where)
    genes, missing = resolve_genes(client, ds, args.genes)
    for m in missing:
        _log(f"  {m}: no such gene in this dataset version -- check the symbol "
             "(case, species, retired symbols) before reading this as 'not expressed'")
    rows = detection(client, ds, level, genes, filters, split_by=split,
                     min_expression=args.min_expression, cell_types=args.cell_types)
    if args.cell_types:
        absent = set(args.cell_types) - {r["cell_type"] for r in rows}
        for a in sorted(absent):
            _log(f'  {a!r}: no cells at "{level["title"]}" under these filters')
    if args.csv:
        write_csv(args.csv, EXPR_FIELDS, rows)
    if args.format == "json":
        emit_json({"dataset": ds, "level": level, "split_by": split, "where": echo,
                   "min_expression": args.min_expression,
                   "genes": list(genes.values()), "missing_genes": missing,
                   "n_rows": len(rows), "rows": rows})
    else:
        _text_rows(rows, ["gene", "cell_type", "group_value", "n_detected", "n_cells",
                          "pct_detected"])
    return 0


def build_parser() -> argparse.ArgumentParser:
    ap = argparse.ArgumentParser(
        prog="abc-atlas",
        description="Read cell-type taxonomy, marker and expression evidence out of the "
                    "Allen Brain Cell (ABC) Atlas.")
    ap.add_argument("--version", action="version", version=f"abc-atlas {__version__}")
    sub = ap.add_subparsers(dest="cmd", required=True)

    p = sub.add_parser("datasets", help="List datasets with their ids and versions")
    _common(p, dataset=False)
    p.set_defaults(func=cmd_datasets)

    p = sub.add_parser("features", help="List a dataset's feature types: taxonomy "
                                        "levels, anatomy, donor metadata")
    _common(p)
    p.set_defaults(func=cmd_features)

    p = sub.add_parser("link", help="Pull dataset, feature and value ids out of an "
                                    "abcatlas share link")
    p.add_argument("url")
    _common(p, dataset=False)
    p.set_defaults(func=cmd_link)

    p = sub.add_parser("taxonomy", help="Every value at one taxonomy level, with parents")
    _common(p)
    p.add_argument("--level", required=True, help="Feature title or id, e.g. Subclass")
    p.add_argument("--counts", action="store_true", help="Add n_cells per value (one call)")
    p.add_argument("--taxa", action="store_true",
                   help="Add accession ids and taxonomy name from the taxon records")
    p.add_argument("--markers", action="store_true",
                   help="Add marker gene sets (implies --taxa)")
    p.set_defaults(func=cmd_taxonomy)

    p = sub.add_parser("taxon", help="Taxon records and marker genes by exact name")
    p.add_argument("names", nargs="+")
    p.add_argument("--taxonomy", help="Only taxonomies whose name contains this")
    p.add_argument("--no-markers", action="store_true")
    _common(p, dataset=False)
    p.set_defaults(func=cmd_taxon)

    p = sub.add_parser("counts", help="Cell counts grouped by features, optionally filtered")
    _common(p)
    p.add_argument("--group-by", nargs="+", metavar="FEATURE")
    p.add_argument("--where", action="append", metavar="FEATURE=VALUE",
                   help="Repeatable. Same feature repeated = OR; different features = AND")
    p.set_defaults(func=cmd_counts)

    p = sub.add_parser("expression", help="Fraction of cells per cell type expressing "
                                          "each gene")
    _common(p)
    p.add_argument("--genes", nargs="+", required=True)
    p.add_argument("--level", required=True, help="Cell-type level: feature title or id")
    p.add_argument("--cell-types", nargs="+", metavar="NAME",
                   help="Restrict output rows. Does not reduce transfer.")
    p.add_argument("--split-by", metavar="FEATURE",
                   help="Also split each cell type by this feature, e.g. Genus or "
                        "'Dissection ROI'")
    p.add_argument("--where", action="append", metavar="FEATURE=VALUE")
    p.add_argument("--min-expression", type=float, default=0.0,
                   help="Detection threshold, value >= this on the portal's scale "
                        "(default 0: any stored, i.e. nonzero, value)")
    p.set_defaults(func=cmd_expression)
    return ap


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    try:
        return args.func(args)
    except AbcError as e:
        _log(f"error: {e}")
        return 1


if __name__ == "__main__":  # pragma: no cover
    sys.exit(main())
