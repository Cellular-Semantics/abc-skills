---
name: abc-datasets
description: Find datasets in the Allen Brain Cell (ABC) Atlas and the ids every other ABC query needs — dataset, data collection, version, and feature types (taxonomy levels, anatomy, donor, species). Also reads an abcatlas share link (knowledge.brain-map.org/abcatlas#...) back into those ids. Use first, before any other abc-tools skill, whenever you have a dataset name or a share link rather than ids.
---

# abc-datasets

List what the ABC Atlas holds, and resolve a dataset or a share link to the ids
the other `abc-tools` skills take.

## When to invoke

- "what's in the ABC atlas / which BICAN datasets are there?"
- "here's an abcatlas link, what is it showing?"
- before `abc-taxonomy`, `abc-cell-counts` or `abc-gene-expression`, to find a
  dataset's taxonomy level names and metadata fields

## Command

```sh
abc-atlas() { uvx --from "https://github.com/Cellular-Semantics/abc-skills/archive/refs/tags/pkg-abc-client--v0.1.0.tar.gz#subdirectory=packages/abc-client" abc-atlas "$@"; }

abc-atlas datasets --format text
abc-atlas features "10x scRNAseq whole brain" --format text
abc-atlas link "https://knowledge.brain-map.org/abcatlas#AQIBQVA4..."
```

Define it as a **function**, not a variable: `X="uvx …"; $X datasets` does not
re-split into words in zsh. Needs `uv` and, on first run, network access to
GitHub. Expects `abc-client` 0.1.0 or later (`abc-atlas --version`).

Every command that takes a dataset accepts its id or its exact short title
(case-insensitive). JSON on stdout, progress on stderr; `--format text` for a
summary, `--csv FILE` to keep the rows.

## Output

`datasets`: one row per dataset — `dataset_id`, `collection_id`, `version`,
`short_title`, `title`.

`features`: one row per feature type cells carry — `feature_type_id`, `title`,
`kind` (`CATEGORICAL`, `NUMERIC`, …), and for taxonomy and anatomy levels
`hierarchy_title` and `level` (0 = root). **The `title` is what `--level`,
`--group-by` and `--where` take**, so read it here rather than guessing: the
whole mouse brain calls its region field "Dissection Region", the basal ganglia
atlas "Dissection ROI", and its species field "Genus".

`link`: `datasets` and `feature_types` found in the link, `values` (selected
filter values, e.g. `309 CB PLI Gly-Gaba`), and `unrecognised_ids` (usually the
viewer's visualisation and annotation ids, which no abc-tools command needs).

## Traps

- **Versions differ per dataset**, v0 to v5, and gene indexes differ between
  versions of one collection. The client always reads the version from the
  server; never hand-construct a query with `v0`.
- **Several datasets can share a collection.** The whole mouse brain 10x data
  is one collection with a whole-brain dataset and seven regional subsets
  ("10x scRNAseq Pallium-Glut", …). Counts differ between them; say which you
  used.
- **"with Imputed Genes" datasets carry imputed expression**, not measured.
  Fine for orientation; do not cite their detection rates as evidence of
  expression.
- **MERFISH and Xenium datasets measure a gene panel** (hundreds of genes, not
  the transcriptome). A gene absent there is unmeasured, not unexpressed.
- A share link is a binary state blob. `link` lists its strings; it does not
  reconstruct the view (zoom, colouring, panel layout).

## Verified against

- 31 datasets listed on 2026-11-27, including WMB 10x and MERFISH, HMBA basal
  ganglia cross-species, HMBA marmoset subcortex, Developing Mouse Visual
  Cortex, SEA-AD (MTG, CaH, multiregion), and the 10x aged-adult and
  Parkinson's cohorts.
- A real two-panel share link resolves to the WMB 10x and MERFISH-imputed
  datasets, the Class/Subclass/Supertype/Cluster levels, and the filter value
  `309 CB PLI Gly-Gaba`.
