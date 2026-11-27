---
name: abc-cell-counts
description: Count cells in an Allen Brain Cell (ABC) Atlas dataset grouped by any categorical fields — cell type × dissection region, × donor, × sex, × species — and filtered by others. Aggregated server-side, one call. Use to check where a cell type is found, whether a name's anatomical claim holds, how a type splits across species or donors, or how big a node is.
---

# abc-cell-counts

Cross-tabulate cells by any categorical features of a dataset. The server does
the aggregation, so a 4-million-cell atlas costs one request.

## When to invoke

- "where is \<cell type\> found?" — group by dissection region
- "is this really a cerebellar type?" — a name prefix like `CB`, `STRd`, `HY`
  is an anatomical claim; check it against the dissection
- "how does this group split across human, macaque and marmoset?"
- "is this cluster driven by one donor?" — group by donor id
- sizes of nodes before deciding what to investigate

## Command

```sh
abc-atlas() { uvx --from "https://github.com/Cellular-Semantics/abc-skills/archive/refs/tags/pkg-abc-client--v0.1.0.tar.gz#subdirectory=packages/abc-client" abc-atlas "$@"; }

abc-atlas counts "10x scRNAseq whole brain" --group-by Subclass "Dissection Region" \
    --where "Class=28 CB GABA" --format text

abc-atlas counts HMBA-10XMultiome-BG-Cross-Species --group-by Genus \
    --where "Group=STRd D1 Matrix SPN"
```

- `--group-by FEATURE ...` — feature titles or ids from `abc-datasets`. None
  gives the total.
- `--where FEATURE=VALUE` — repeatable. **Repeating a feature ORs** its values;
  different features AND. Values match exactly.

## Output

`rows`: one per combination, keyed by feature title, plus `n_cells`, largest
first. Combinations with no cells are absent. `where` echoes the filters as
resolved, so the output says what was counted.

## Reading it

- A dissection region is where tissue was **taken**, not where a cell **sits**.
  Dissections overlap neighbouring structures, so a small fraction of a type in
  an unexpected region is expected. Weigh the bulk, not the tail.
- For spatial position, use a MERFISH dataset of the same taxonomy and group by
  its anatomical (CCF) levels.
- Donor and species splits answer "is this one sample's artefact?" — a cluster
  that is 95% one donor deserves suspicion before it gets a new CL term.

## Traps

- Feature titles differ between datasets ("Dissection Region" in WMB,
  "Dissection ROI" and "Genus" in the basal ganglia atlas). List them with
  `abc-datasets` first; a wrong title fails with the list of valid ones.
- Regional subset datasets (e.g. "10x scRNAseq Pallium-Glut") share the
  collection of the whole-brain dataset but count only their subset. Use the
  whole-brain dataset for distribution questions.

## Verified against

- WMB 10x, `28 CB GABA` by subclass × region: `311 CBX MLI Megf11 Gaba` 30,795
  in CB; `309 CB PLI Gly-Gaba` 4,223 of its 4,471 cells in CB.
- HMBA BG, `STRd D1 Matrix SPN` by genus: human 122,353, macaque 67,381,
  marmoset 31,781.
