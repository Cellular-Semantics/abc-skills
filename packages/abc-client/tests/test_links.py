import pytest

from abc_client.errors import AbcError
from abc_client.links import classify, strings_in_link

# A real share link: whole mouse brain 10x filtered to one subclass, beside the
# MERFISH imputed-genes dataset.
LINK = ("https://knowledge.brain-map.org/abcatlas#AQIBQVA4Sk5ONUxZQUJHVk1HS1kxQgACUTFOQ1dXUEc2Rlow"
        "RE5JWEpCUQADBAFGUzAwRFhWMFQ5UjFYOUZKNFFFAAIAAAFRWTVTOEtNTzVITEpVRjBQMDBLAAIBMzA5IENCIFBM"
        "SSBHbHktR2FiYQAAATE1Qks0N0RDSU9GMVNMTFVXOVAAAgAAAUNCR0MwVTMwVlY5SlBSNjBUSlUAAgAABAEBAoGs"
        "xo6BlhUgA4OMJ%2FaEWBhNAAUABgEBAlFZNVM4S01PNUhMSlVGMFAwMEsAAAhHNEk0R0ZKWEpCOUFUWjNQVFgx"
        "AAlMVkRCSkFXOEJJNVlTUzFRVUJHAAoACwFub25lAAJub25lAAMBBAEAAiMwMDAwMDAAA8gBAAUBAQIjMDAwMDAw"
        "AAPIAQAADAANAX8AAAACfwAAAAAOAX8AAAACflZVVQN0aGVtZQAAAAFLOUpOMjNQMjRLUUNHSzlVNzVBAAJIU1la"
        "UFpXMTY2OVU4MjFCV1lQAAMEAUZTMDBEWFYwVDlSMVg5Rko0UUUAAgAAAVFZNVM4S01PNUhMSlVGMFAwMEsAAgEz"
        "MDkgQ0IgUExJIEdseS1HYWJhAAABMTVCSzQ3RENJT0YxU0xMVVc5UAACAAABQ0JHQzBVMzBWVjlKUFI2MFRKVQAC"
        "AAAEAQAChFC%2FH4OCCX8DhB63ZITEPdkEMk5RVElFN1RBTVA4UFFBSE80UAAFga%2BmSoHprA6BoIFHgJLV6AYA"
        "BwAABQAGAQECUVk1UzhLTU81SExKVUYwUDAwSwAACFZGT0ZZUEZRR1JLVURRVVozRkYACUxWREJKQVc4Qkk1WVNT"
        "MVFVQkcACgALAVRMT0tXQ0w5NVJVMDNEOVBFVEcAAjczR1ZURFhERUdFMjdNMlhKTVQAAwEEAQACIzAwMDAwMAAD"
        "yAEABQEBAiMwMDAwMDAAA8gBAAAMAA0BfwAAAAJ%2FAAAAAA4BfwAAAAJ%2BVlVVA3RoZW1lAAAAAgMDAAA%3D")

DATASETS = [{"dataset_id": "Q1NCWWPG6FZ0DNIXJBQ", "collection_id": "AP8JNN5LYABGVMGKY1B"},
            {"dataset_id": "HSYZPZW1669U821BWYP", "collection_id": "K9JN23P24KQCGK9U75A"}]


def test_strings_come_out_in_order():
    s = strings_in_link(LINK)
    assert s[:3] == ["AP8JNN5LYABGVMGKY1B", "Q1NCWWPG6FZ0DNIXJBQ", "FS00DXV0T9R1X9FJ4QE"]
    assert "309 CB PLI Gly-Gaba" in s


def test_classify_separates_ids_values_and_noise():
    feats = {"Q1NCWWPG6FZ0DNIXJBQ": [{"feature_type_id": "QY5S8KMO5HLJUF0P00K",
                                     "title": "Subclass"}]}
    out = classify(strings_in_link(LINK), DATASETS, feats)
    assert [d["dataset_id"] for d in out["datasets"]] == ["Q1NCWWPG6FZ0DNIXJBQ",
                                                          "HSYZPZW1669U821BWYP"]
    assert [f["title"] for f in out["feature_types"]] == ["Subclass"]
    assert out["values"] == ["309 CB PLI Gly-Gaba"]
    assert "FS00DXV0T9R1X9FJ4QE" in out["unrecognised_ids"]


def test_link_without_state():
    with pytest.raises(AbcError, match="after '#'"):
        strings_in_link("https://knowledge.brain-map.org/abcatlas")
