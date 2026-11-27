# abc-skills

Agentic skills for reviewing cell-type annotations and their Cell Ontology
mappings in the [Allen Brain Cell (ABC) Atlas](https://knowledge.brain-map.org/abcatlas),
plus the package they call. The ABC Atlas is where BICAN taxonomies are
published — whole mouse brain, HMBA basal ganglia, developing visual cortex,
SEA-AD — and, unlike the datasets in CAP, most of them will have no CAP
counterpart.

The split is deliberate: **skills hold judgment** — when to use a capability, how
to read the result, what the traps are — and **packages hold deterministic logic**,
with dependencies, tests and tagged releases. A skill calls code through a CLI; it
never contains non-trivial code. This repo follows
[cap_skills](https://github.com/Cellular-Semantics/cap_skills) and
[atlas-skills](https://github.com/Cellular-Semantics/atlas-skills) in layout,
tooling and release process.

## Layout

```
packages/abc-client/     ABC Atlas GraphQL client + `abc-atlas` CLI
plugins/abc-tools/       the skills, pinned to a package tag
.claude-plugin/          marketplace manifest
scripts/versions.py      bump check, release planning, pin report
docs/api-notes.md        the undocumented API: endpoints, how they were found, facts relied on
docs/pins.md             plugin -> package pins on main (generated)
docs/package-iteration.md  changing the package while a skill uses it
```

Nothing under `plugins/` imports from, or references by relative path, anything
outside its own directory. Everything a skill needs at runtime arrives as a pinned,
installable dependency.

## What is here

| skill | does |
|---|---|
| `abc-datasets` | lists datasets with their ids and versions, lists a dataset's taxonomy levels and metadata fields, and reads an abcatlas share link back into ids |
| `abc-taxonomy` | every node at a taxonomy level with parent, cell count, accession id and published marker genes; or taxon records by name |
| `abc-cell-counts` | cells grouped by any categorical fields (cell type × region, donor, sex, species) and filtered by others |
| `abc-gene-expression` | fraction of cells expressing each gene, per cell type, optionally split by species, region or donor |

Everything is aggregated server-side: no per-cell data and no files are
downloaded, so a 4-million-cell atlas costs a handful of requests.

**No Cell Ontology mappings are exposed by the ABC Atlas.** These skills supply
the evidence; mapping is done with the `onto-mapping` plugin in atlas-skills,
or OLS.

## Using the plugin

Prerequisites: `uv`, and network access to GitHub on first run. The skills call
their CLI through `uvx`, which builds and caches it; nothing else to install.

```sh
claude plugin marketplace add Cellular-Semantics/abc-skills --scope local
claude plugin install abc-tools@abc-skills --scope local
```

| scope | written to | who gets it |
|---|---|---|
| `local` | `.claude/settings.local.json` (gitignored) | you, in this checkout |
| `project` | `.claude/settings.json` (committed) | everyone who clones the repo |
| `user` | `~/.claude/settings.json` | you, everywhere |

For a team repo, use `--scope project` and commit `.claude/settings.json`.
`cap-tools` and the atlas-skills plugins install the same way and sit alongside.

## Use the CLI directly

```sh
# A function, not a variable: `X="uvx …"; $X …` does not re-split in zsh.
abc-atlas() { uvx --from "https://github.com/Cellular-Semantics/abc-skills/archive/refs/tags/pkg-abc-client--v0.1.0.tar.gz#subdirectory=packages/abc-client" abc-atlas "$@"; }

abc-atlas datasets --format text
abc-atlas features "10x scRNAseq whole brain" --format text
abc-atlas taxonomy "10x scRNAseq whole brain" --level Subclass --counts --markers
abc-atlas counts "10x scRNAseq whole brain" --group-by Subclass "Dissection Region" \
    --where "Class=28 CB GABA"
abc-atlas expression HMBA-10XMultiome-BG-Cross-Species --level Group \
    --genes DRD1 DRD2 --cell-types "STRd D1 Matrix SPN" --split-by Genus
```

stdout is JSON with stable field names; stderr is progress. `--csv FILE` also
writes CSV.

**Be gentle with the endpoint.** It is public, unauthenticated and
undocumented. Requests are serial and paced inside the client; do not
parallelise.

## Making a change

The plugin and the package have separate versions. Bump what you changed, open a
PR, merge. **Tagging and releasing are automatic** — never tag by hand.

| You changed | Bump | Also |
|---|---|---|
| Skill text only | `plugin.json` | — |
| Package code, compatible | `pyproject.toml` | to ship it: move the skills' pin to `pkg-abc-client--v<new>`, bump `plugin.json`, regenerate `docs/pins.md` |
| CLI flags or output (breaking) | as above, minor while 0.x | update every skill that relies on the old behaviour |
| Package tests, READMEs, the top-level `docs/` | nothing | — |

Before pushing:

```sh
./dev.sh                                                     # everything CI runs offline
python3 scripts/versions.py check-bumps --base origin/main   # did you bump what you changed?
python3 scripts/versions.py report > docs/pins.md            # after moving a pin
```

See `docs/package-iteration.md` for trying package changes before releasing them.

### When a check fails

| Check | Fix |
|---|---|
| `version-bumps`: "the version is still X" | bump the version file it names |
| `version-bumps`: "tag … already exists" | that version is released; bump past it |
| `pins-report`: "docs/pins.md is stale" | `python3 scripts/versions.py report > docs/pins.md` |
| `skill-pins-resolve`: "DOES NOT RESOLVE" | the pin names a tag that doesn't exist — usually a typo, or the package version wasn't bumped to match |
| `nightly` | an old release no longer installs or passes tests, usually a dependency change upstream; the job log names the tag |
| `release` failed after merge | fix the cause, then re-run it: `gh workflow run release.yml` |

## Develop

```sh
./dev.sh            # package, release tooling, pins report
./dev.sh -m live    # also hit the ABC Atlas API (excluded from CI)
```

The live suite exists because the offline suite cannot tell whether a query
body still matches an undocumented server. It also pins numbers from real
reviews: Slc6a5 in 1,098 of 4,471 cells of `309 CB PLI Gly-Gaba`, all 338 WMB
subclasses joining to taxon records (which guards the server's silent 50-row
page), and DRD1's version-specific gene index. When it fails, start from
`docs/api-notes.md`.

## How releases are automated

| | Plugin | Package |
|---|---|---|
| Version lives in | `plugins/abc-tools/.claude-plugin/plugin.json` | `packages/abc-client/pyproject.toml` |
| Tag | `abc-tools--v<version>` | `pkg-abc-client--v<version>` |
| Read by | a project's own marketplace entry | the `uvx --from …/<tag>.tar.gz` line in each skill |

| Workflow | When | What |
|---|---|---|
| `test` | every PR and push | lint; plugin validation; tests on Python 3.11–3.13; `docs/pins.md` current; the package installs from a source archive; every skill pin resolves; on PRs, `version-bumps` |
| `release` | after `test` passes on main | tags any version that has no tag yet (package first, then plugin) and writes a GitHub Release for each |
| `nightly` | 03:17 UTC daily | re-installs every pin used by main and the newest 3 plugin releases, and runs the package tests at each pinned tag |

A pin to a package version released in the same PR can't resolve before merge,
since its tag doesn't exist yet. CI checks that pin against the PR's commit
instead, and `release` tags the package before the plugin.

## Rules for changes

- Deterministic and testable → the package, with tests. About when/how/why → skill text.
- CLI output for agents is JSON with stable field names, and every CLI supports
  `--version`.
- Pin skills to tags, never to a branch.
- Every claim in a skill's "Verified against" was observed, with the date the
  live tests record. Update the numbers when an upstream data release moves them.
