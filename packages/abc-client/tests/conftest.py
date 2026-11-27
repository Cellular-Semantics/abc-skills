"""Shared fakes. No test in this package touches the network."""
from __future__ import annotations

import pytest

DATASETS = {"bkpDatasets": {"nodes": [
    {"referenceId": "Q1NCWWPG6FZ0DNIXJBQ", "dataCollectionReferenceId": "AP8JNN5LYABGVMGKY1B",
     "projectReferenceId": "P1", "shortTitle": "10x scRNAseq whole brain",
     "title": "Whole mouse brain", "version": "v0"},
    {"referenceId": "QZQ2QBMU4T5I47D1K4F", "dataCollectionReferenceId": "EIUALPYNGZ5VU7Y2Y02",
     "projectReferenceId": "P2", "shortTitle": "HMBA-10XMultiome-BG-Cross-Species",
     "title": "Basal ganglia", "version": "v3"},
    {"referenceId": "DUPA", "dataCollectionReferenceId": "C1", "projectReferenceId": None,
     "shortTitle": "Neurons", "title": None, "version": "v0"},
    {"referenceId": "DUPB", "dataCollectionReferenceId": "C2", "projectReferenceId": None,
     "shortTitle": "neurons", "title": None, "version": "v1"},
]}}


def ft(ref, title):
    return {"referenceId": ref, "title": title}


# Members listed out of order on purpose: the client must sort by priorityOrder.
DISPLAY = {"getDisplayProperty": {"displayFeatures": [
    {"type": "HIERARCHICAL", "featureType": ft("TAX", "Whole mouse brain taxonomy"),
     "featureSet": [{"featureType": ft("SUBC", "Subclass"), "priorityOrder": 1},
                    {"featureType": ft("CLAS", "Class"), "priorityOrder": 0}]},
    {"type": "CATEGORICAL", "featureType": ft("ROI", "Dissection Region")},
    {"type": "CATEGORICAL", "featureType": ft("SEX", "Sex")},
    {"type": "HIERARCHICAL", "featureType": ft("CCF", "Anatomy"),
     "featureSet": [{"featureType": ft("DIV", "Division"), "priorityOrder": 5}]},
]}}


def value(ft_id, ref, val, parent=None, color="#000000"):
    return {"color": color, "featureTypeValueIndex": {
        "featureType": {"referenceId": ft_id}, "referenceId": ref,
        "parentReferenceId": parent, "value": val, "priorityOrder": 0}}


VALUES = [
    value("CLAS", "C28", "28 CB GABA"),
    value("CLAS", "C01", "01 IT-ET Glut"),
    value("SUBC", "S309", "309 CB PLI Gly-Gaba", parent="C28"),
    value("SUBC", "S001", "001 CLA-EPd-CTX Car3 Glut", parent="C01"),
]


def errors(message):
    return {"errors": [{"message": message}]}


class FakeClient:
    """Stands in for GraphQLClient: dispatches on operation name.

    Handlers are callables taking the variables dict and returning the `data`
    payload, or plain payloads for operations answered the same way every time.
    """

    def __init__(self, handlers: dict):
        self.handlers = {"datasets": DATASETS, "displayFeatures": DISPLAY, **handlers}
        self.calls: list[tuple[str, dict]] = []

    def call(self, op, variables, query):
        assert query, f"{op} was called with an empty query body"
        self.calls.append((op, variables))
        try:
            h = self.handlers[op]
        except KeyError:  # pragma: no cover - a test asked for something unstubbed
            raise AssertionError(f"unstubbed operation: {op}") from None
        return h(variables) if callable(h) else h

    def ops(self) -> list[str]:
        return [op for op, _ in self.calls]


@pytest.fixture
def wmb():
    return {"dataset_id": "Q1NCWWPG6FZ0DNIXJBQ", "collection_id": "AP8JNN5LYABGVMGKY1B",
            "project_id": "P1", "version": "v0", "short_title": "10x scRNAseq whole brain",
            "title": "Whole mouse brain"}
