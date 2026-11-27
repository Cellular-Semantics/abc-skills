# abc-client

Read cell-type taxonomy, marker and expression evidence out of the
[Allen Brain Cell (ABC) Atlas](https://knowledge.brain-map.org/abcatlas), through
the public GraphQL endpoint its web viewer uses. No browser, no login, no file
download: every count is aggregated server-side.

The endpoint is **undocumented**. Its queries were recovered from the viewer's
network traffic and JS bundle (see `docs/api-notes.md` in the repository), and it
can change without notice. The live tests exist to catch that.

```sh
abc-atlas datasets --format text
abc-atlas features "10x scRNAseq whole brain" --format text
abc-atlas link "https://knowledge.brain-map.org/abcatlas#AQIBQVA4..."
abc-atlas taxonomy "10x scRNAseq whole brain" --level Subclass --counts --markers
abc-atlas taxon "309 CB PLI Gly-Gaba" --format text
abc-atlas counts "10x scRNAseq whole brain" --group-by Subclass "Dissection ROI" \
    --where "Class=28 CB GABA"
abc-atlas expression HMBA-10XMultiome-BG-Cross-Species --level Group \
    --genes DRD1 DRD2 PENK --cell-types "STRd D1 Matrix SPN" --split-by Genus
```

stdout is JSON with stable field names; stderr is progress. `--csv FILE` also
writes the rows as CSV. Every command takes `--delay` (default 0.25 s between
calls; requests are always serial).

## Develop

```sh
uv venv && uv pip install -e ".[test]"
pytest            # offline, a fake client stands in for the server
pytest -m live    # hits the real API
```
