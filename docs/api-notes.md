# The ABC Atlas API: what we know and how we found it

The Allen Brain Cell (ABC) Atlas viewer at
`knowledge.brain-map.org/abcatlas` is a client of the Brain Knowledge Platform
(BKP) GraphQL server. Allen publishes no documentation for it. Everything in
`abc-client` rests on what is recorded here, so when something breaks, start
here.

Recorded 2026-11-27.

## Endpoints

| Host | What | Used here |
|---|---|---|
| `bkp-server-prod.aibs-bmp-prod.net/graphql` | Apollo/HotChocolate GraphQL. Datasets, taxonomy, taxon records, markers, cell counts, gene lookup. No auth. | yes |
| `d1yhz8il7stfac.cloudfront.net/<dataset>/…/r*.bin` | Static binary tiles for the scatter plots: coordinates and per-cell colour indexes. | no |
| `prod-sfs.brain.allentech.org/api/v1/Annotation/…/annotation.bin` | CCF anatomy polygons for MERFISH sections. | no |
| `motivated-frog-5358794330.strapiapp.com/graphql` | The site's CMS: page text and info panels. | no |

`bkp-server-test.aibs-bmp-test.net` and `bkp-server-dev.aibs-bmp-dev.net` are
also named in the bundle. Do not use them.

## How the queries were found

1. Load a share link in headless Chromium with Playwright, recording every
   request and saving GraphQL request/response pairs and the `/_astro/*.js`
   bundles.
2. Introspection is disabled (`INTROSPECTION_DISABLED`), so the bundles are the
   schema: about 90 operations appear as template literals (`grep -oE
   '(query|mutation) [A-Za-z_]+' *.js`). The richest file is
   `server.worker-*.js`.
3. Argument and filter shapes not visible in a query body come from the
   server's validation errors, which name the expected type and, for an unknown
   field, often suggest the right one ("Did you mean …"). Enum values were read
   from the bundle's enum objects (`CellFilterType`: `METADATA`, `GENE`;
   operators: `EQ`, `BETWEEN`, `CONTAINS`, `CONTAINED_IN`, `STARTS_WITH`,
   `IS_NUMERIC_NULL`).

## Facts the client depends on

| Fact | Evidence |
|---|---|
| Every cell query needs dataset id, collection id and version together (`DatasetFilter`). | All captured `cellCounts` calls. |
| Versions differ between datasets (v0–v5). | `bkpDatasets`. |
| Gene `index` differs between versions of one collection. | DRD1 in collection `EIUALPYNGZ5VU7Y2Y02`: index 4838 in v0, 13649 in v2 and v3. |
| Only nonzero expression is stored. | Slc6a5 in 309 CB PLI Gly-Gaba: a gene filter of `[0,100]` and `[0.000001,100]` both count 1,098, and a `cellRangeCounts` bin of `[0,0.001]` is empty. |
| `cellCounts` takes a `GENE` filter (`field` = gene index as string, `operator: BETWEEN`, `value: "[lo,hi]"`) and a `groupBy`. | Expressing cells per subclass in one call, matching per-subclass `cellRangeCounts` exactly (1,098; 15). |
| `filters` is a list of OR-groups, ANDed. | Gene filter AND subclass filter gives the per-subclass number. |
| `taxonInfo` and `taxonMarkerGeneAssociationInfo` are offset-paged (`skip`/`take`, type `Long`), default 50 rows, no ceiling seen up to 5,000. | 338 reference ids in, 50 rows out without `take`. |
| A dataset's cell-property `referenceId` is the taxon `referenceId`. | `309 CB PLI Gly-Gaba`: `XE63ZHWJ4JE3B90T0EG` in both. |
| Taxon records carry no Cell Ontology term. | No such field found by probing (`ontology`, `cellOntology`, `clTerm`, `ontologyTerm`, `xref`, …). Only the 2020 MOp taxonomies expose a PCL IRI, via `getCellTypesTaxonomyInfo`. |

## Not yet used, worth a look

- `cellRangeCounts` — expression histograms within a filter: a distribution
  rather than a fraction.
- `cellInfo` — per-cell property rows, paged by `prevPageMaxIndex`.
- `getNumericProperties` — numeric per-cell fields (QC metrics, age).
- `searchCellTypes(q, species)` — free-text taxon search.
- `getCellTypesTaxonomyInfo(taxonomyId)` — cell type cards for the 2020 MOp
  taxonomies (CCN201912131/2, CCN202002013), with aliases, NS-Forest markers
  and PCL IRIs.
- The connectomics and specimen queries (`ConnectionCounts`, `specimensTable`, …).

## Share links

The fragment after `#` is URL-encoded base64 of the viewer's binary state:
tag bytes, varints and null-terminated strings. `abc-client` only extracts the
strings, which is enough to recover dataset, feature-type and filter-value ids.
A full codec lives in the viewer's bundle; porting it would allow writing links
back into the viewer.
