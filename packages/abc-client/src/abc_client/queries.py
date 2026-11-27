"""The GraphQL documents this package sends.

Introspection is disabled on the server, so there is no schema to generate
these from. Each one is adapted from a query the ABC Atlas web client sends --
its JS bundle (`/_astro/*.js` on knowledge.brain-map.org) carries them as
template literals -- trimmed to the fields used here. Filter and argument
shapes not in the bundle were confirmed against the server's validation
errors, which name the expected type.

`taxonInfo` and `taxonMarkerGeneAssociationInfo` are offset-paged lists, not
connections: without `take` they silently return the first 50 rows. Both are
always sent with skip/take and a total order so pages cannot overlap.

If a call fails with "Cannot query field ..." the server has changed. Re-capture
the page's traffic and compare; see docs/api-notes.md in the repository.
"""

DATASETS = """
query datasets {
  bkpDatasets(order: {priorityOrder: ASC}, first: 50) {
    nodes { referenceId dataCollectionReferenceId projectReferenceId shortTitle title version }
  }
}"""

DISPLAY_FEATURES = """
query displayFeatures($datasetId: String!) {
  getDisplayProperty(displayPropertyFilter: {type: DATASET, typeReferenceId: $datasetId}) {
    ... on DatasetDisplayProperty {
      displayFeatures {
        type
        featureType { referenceId title }
        ... on HierarchicalDisplayProperty {
          featureSet { featureType { referenceId title } priorityOrder }
        }
      }
    }
  }
}"""

CELL_PROPERTIES = """
query cellProperties($datasetId: String!, $version: String!, $featureTypeIds: [String!]!, $first: Int!, $after: String) {
  cellProperties(
    first: $first
    after: $after
    where: {and: [{dataset: {referenceId: {eq: $datasetId}, version: {eq: $version}}}, {featureType: {referenceId: {in: $featureTypeIds}}}]}
    order: [{featureTypeValueIndex: {priorityOrder: ASC}}, {featureTypeValueIndex: {value: ASC}}]
  ) {
    nodes {
      color
      featureTypeValueIndex { featureType { referenceId } referenceId parentReferenceId value priorityOrder }
    }
    pageInfo { hasNextPage endCursor }
  }
}"""

TAXON_INFO = """
query taxonInfo($where: CellTypeTaxonFilterInput, $skip: Long, $take: Long) {
  taxonInfo(where: $where, skip: $skip, take: $take, order: [{referenceId: ASC}]) {
    name
    accessionId
    referenceId
    cellTypeSet { name }
    cellTypeTaxonomy { name }
    parent { name accessionId parent { name accessionId } }
  }
}"""

MARKERS = """
query markerGenes($referenceIds: [String!], $skip: Long, $take: Long) {
  taxonMarkerGeneAssociationInfo(
    where: {cellTypeTaxon: {referenceId: {in: $referenceIds}}}
    skip: $skip
    take: $take
    order: [{cellTypeTaxon: {referenceId: ASC}}, {shortTitle: ASC}]
  ) {
    shortTitle
    cellTypeTaxon { referenceId name }
    markerGeneSet { name ordinal }
  }
}"""

CELL_COUNTS = """
query cellCounts($datasetFilter: DatasetFilter, $filters: [[CellFilterInput!]], $groupBy: [String!]) {
  cellCounts(datasetFilter: $datasetFilter, filters: $filters, groupBy: $groupBy) {
    properties { property value }
    count
  }
}"""

GENES = """
query genes($where: CellGeneFilterInput) {
  cellGenes(where: $where) {
    nodes { symbol index min max version }
  }
}"""
