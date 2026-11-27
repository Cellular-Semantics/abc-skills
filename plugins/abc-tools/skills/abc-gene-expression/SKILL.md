---
name: abc-gene-expression
description: Measure what fraction of cells in each Allen Brain Cell (ABC) Atlas cell type express named genes, optionally split by species, region or donor. Aggregated server-side — one call per gene covers every cell type. Use to check whether a published or proposed marker is actually expressed in a population and absent from its siblings, before citing it in a Cell Ontology mapping or new-term request.
---

# abc-gene-expression

Per gene, count the cells of every cell type with nonzero expression, and
divide by the cell type's size. No per-cell data is transferred.

This answers what a marker list cannot: **is this gene expressed in this
population, and how much less in its neighbours?**

## When to invoke

- "is \<gene\> expressed in \<cell type\> in the ABC atlas?"
- "does this marker separate \<type\> from its siblings?"
- checking `abc-taxonomy` markers one gene at a time
- "is this marker conserved across human, macaque and marmoset?"
  (`--split-by Genus`)

**Not** for discovering markers — start from `abc-taxonomy`'s published sets.

## Command

```sh
abc-atlas() { uvx --from "https://github.com/Cellular-Semantics/abc-skills/archive/refs/tags/pkg-abc-client--v0.1.0.tar.gz#subdirectory=packages/abc-client" abc-atlas "$@"; }

abc-atlas expression "10x scRNAseq whole brain" --level Subclass \
    --genes Slc6a5 Gad2 --where "Class=28 CB GABA" --format text

abc-atlas expression HMBA-10XMultiome-BG-Cross-Species --level Group \
    --genes DRD1 DRD2 --cell-types "STRd D1 Matrix SPN" --split-by Genus
```

- `--level` — the cell-type level to report at (feature title from
  `abc-datasets`).
- `--genes` — symbols, matched case-insensitively with exact case preferred
  (mouse `Gad2`, human `GAD2`).
- `--where FEATURE=VALUE` — restricts the cells counted, e.g. to one class so
  the siblings are the comparison. Same semantics as `abc-cell-counts`.
- `--split-by FEATURE` — one row per (cell type, value).
- `--cell-types NAME ...` — trims the output only.
- `--min-expression X` — count cells with value ≥ X. Default 0: any stored
  value, which is any nonzero value.

## Output

`rows`: `cell_type`, `group_by`, `group_value`, `gene`, `n_cells`,
`n_detected`, `pct_detected`. `group_by`/`group_value` are empty without
`--split-by`. `genes` gives each resolved symbol's index and value range;
`missing_genes` lists symbols with no match.

`pct_detected` is the number that settles marker questions. Read it against
the siblings in the same run, not against an absolute bar: 10x data has a
background floor (Gad2 reaches 9.5% in a glutamatergic subclass, 001
CLA-EPd-CTX Car3 Glut), so 10% in the target is weak and 10% in a sibling is
not evidence against a marker.

## Traps

- **A missing gene is not an unexpressed gene.** Check the symbol: case,
  species, retired symbols (`LRMP` → `IRAG2` in human). On a MERFISH or Xenium
  dataset, missing usually means not on the panel.
- **Imputed datasets** ("… with Imputed Genes") report imputed values. Do not
  cite them as detection.
- **Gene indexes are per dataset version.** The client looks them up for the
  dataset's own version; a hand-built query with another version's index reads
  the wrong gene without any error.
- Values are on the portal's normalised log scale and are not comparable across
  datasets. `pct_detected` is scale-free; `--min-expression` is not, so do not
  carry a threshold between datasets.
- Cost: one call for totals plus one per gene, independent of how many cell
  types come back. Three genes on the 4M-cell whole mouse brain took 8 s end to
  end, dataset lookup included.

## Verified against

- WMB 10x, Subclass: Slc6a5 in `309 CB PLI Gly-Gaba` **1,098 / 4,471 (24.6%)**
  vs 15 / 30,090 in `001 CLA-EPd-CTX Car3 Glut`. The same counts come from the
  viewer's per-subclass histogram query, so the server-side route is checked
  against an independent one. Gad2 99.7% in 309.
- HMBA BG, `STRd D1 Matrix SPN` split by genus: DRD1 marmoset 94.1%, human
  78.9%, macaque 73.7%; DRD2 15.4% / 4.3% / 3.8%. The per-genus totals sum to
  the group's cell count.
