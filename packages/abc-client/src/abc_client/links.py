"""Reading an abcatlas share link.

The part after `#` is URL-encoded base64 of the viewer's own binary state
format: tag bytes, small integers, and null-terminated strings. This module
does not parse that structure. It lists the printable strings in it, in order,
and identifies the ones that are dataset, collection or feature-type ids --
which is all a caller needs to query the same data.
"""
from __future__ import annotations

import base64
import binascii
import re
import urllib.parse

from .errors import AbcError

#: Strings of this length or more are kept: ids are 19+ characters, but a
#: selected value can be a short cell-type name ("Astro").
MIN_STRING = 4

#: Viewer settings that appear as strings in every link, and are not data.
UI_TOKENS = {"none", "theme"}


def strings_in_link(url: str) -> list[str]:
    if "#" not in url:
        raise AbcError("No state in this link: an abcatlas share link carries it after '#'.")
    frag = urllib.parse.unquote(url.split("#", 1)[1])
    try:
        raw = base64.b64decode(frag + "=" * (-len(frag) % 4), validate=False)
    except (binascii.Error, ValueError) as e:
        raise AbcError(f"Could not decode the link state: {e}") from e
    return [s.decode("ascii") for s in re.findall(rb"[\x20-\x7e]{%d,}" % MIN_STRING, raw)]


def classify(strings: list[str], datasets: list[dict], features_by_dataset: dict) -> dict:
    """Split a link's strings into datasets, feature types and other values.

    `features_by_dataset` maps dataset_id -> list_features() output for the
    datasets found in the link.
    """
    ds_by_id = {d["dataset_id"]: d for d in datasets}
    collections = {d["collection_id"] for d in datasets}
    feats = {f["feature_type_id"]: f for fs in features_by_dataset.values() for f in fs}
    found_ds, found_ft, values, unknown = [], [], [], []
    for s in strings:
        if s in ds_by_id:
            if ds_by_id[s] not in found_ds:
                found_ds.append(ds_by_id[s])
        elif s in feats:
            if feats[s] not in found_ft:
                found_ft.append(feats[s])
        elif s in collections or s.startswith("#") or s in UI_TOKENS:
            continue
        elif not s[0].isalnum():
            # A run of bytes that happens to be printable, e.g. "~VUU".
            continue
        elif re.fullmatch(r"[A-Z0-9]{19}", s):
            unknown.append(s)
        else:
            values.append(s)
    return {"datasets": found_ds, "feature_types": found_ft,
            "values": list(dict.fromkeys(values)), "unrecognised_ids": list(dict.fromkeys(unknown))}
