---
name: abc-taxonomy
description: Read a cell-type taxonomy from the Allen Brain Cell (ABC) Atlas — every node at a level with its parent, cell count, accession id (e.g. CS20230722_SUBC_309) and published marker genes — or look up named taxa directly. Use to triage a BICAN taxonomy for Cell Ontology mapping, to get the markers that define a node, or to place a cell type in its hierarchy.
---

# abc-taxonomy

Two views of one taxonomy, joined for you:

- **per dataset**: the values cells carry at each level, their parents, colours
  and cell counts;
- **taxon records** (global): accession id, level name, taxonomy name, parents,
  and marker gene sets.

## When to invoke

- "list the subclasses in the whole mouse brain / groups in the BG atlas"
- "what are the markers for \<node\>?" / "what's the accession for \<node\>?"
- triage of a whole taxonomy before Cell Ontology mapping: names, hierarchy,
  sizes and markers in one table
- placing a cell type: its parent and grandparent

**Not** for whether a marker is actually expressed — published markers are an
assertion; `abc-gene-expression` measures it.

## Command

```sh
abc-atlas() { uvx --from "https://github.com/Cellular-Semantics/abc-skills/archive/refs/tags/pkg-abc-client--v0.1.0.tar.gz#subdirectory=packages/abc-client" abc-atlas "$@"; }

# a whole level, from a dataset
abc-atlas taxonomy "10x scRNAseq whole brain" --level Subclass --counts --markers --csv subclass.csv

# named taxa, no dataset needed
abc-atlas taxon "309 CB PLI Gly-Gaba" "STRd D1 Matrix SPN" --format text
```

`--level` takes a feature title from `abc-datasets` (`features`). Options on
`taxonomy`: `--counts` adds `n_cells` (one call), `--taxa` adds `accession_id`
and `taxonomy`, `--markers` adds marker sets (implies `--taxa`). On `taxon`:
`--taxonomy TEXT` keeps taxonomies whose name contains it; `--no-markers`.

## Output

`taxonomy` rows: `value`, `reference_id`, `parent_value`,
`parent_reference_id`, `color`, and with the flags `n_cells`, `accession_id`,
`taxonomy`, `markers` (`{set title: [genes in published order]}`).

`taxon` rows: `name`, `accession_id`, `level`, `taxonomy`, `parent`,
`parent_accession_id`, `grandparent`, `grandparent_accession_id`, `markers`,
plus a `missing` list of names that matched nothing.

## Reading markers

- The whole mouse brain's sets are described as **"the unique combination of
  gene markers separating this subclass from all the other subclasses"**. It is
  the combination that discriminates; a single gene from it may well be
  expressed in siblings. Check with `abc-gene-expression` before calling one
  gene "the marker".
- Sets come per level and kind: `subclass`, `subclass (transcription factors)`,
  `cluster`, `cluster (MERFISH)`, `group`, … Say which set you cite.
- Coverage varies. All 338 WMB subclasses have sets; in the basal ganglia atlas
  some groups do (`Oligo OPALIN`: MBP, OPALIN) and others have none
  (`STRd D1 Matrix SPN`). An empty `markers` means none published, not none
  exist.

## Traps

- **No Cell Ontology mapping is exposed.** The taxon records carry no CL term.
  Map from the name, hierarchy and markers with the `onto-mapping` plugin
  (atlas-skills) or OLS, and check every CL id there.
- **Names are not unique.** A name can occur in several taxonomies, and one
  taxon can be listed under two taxonomy names (the basal ganglia atlas appears
  as both "Consensus Basal Ganglia Taxonomy (CCN20250428)" and "Mammalian Basal
  Ganglia Consensus Cell Type Atlas", same accession). `taxon` returns every
  match; disambiguate with `--taxonomy`, and key on `accession_id`.
- Join on `reference_id`, never on name. Some taxonomies use the accession id
  as the reference id (basal ganglia); others use opaque ids (whole mouse
  brain).
- The taxon queries page silently at 50 rows if asked without paging. The
  client pages; if you ever query by hand, pass `skip`/`take`.

## Verified against

- WMB 10x, Subclass: 338 values, all with accession ids and marker sets; cell
  counts sum to 4,042,976. `309 CB PLI Gly-Gaba` → `CS20230722_SUBC_309`,
  parent `28 CB GABA`, markers Bmp6, Slc6a5, Zic1, Shisa9, Rgs6.
- HMBA BG cross-species, Group: 61 values; parents resolve across all five
  levels (Neighborhood → Cluster).
