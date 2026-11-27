#!/usr/bin/env bash
# Set up the package for local development and run every offline check CI runs.
#
#   ./dev.sh              offline suite and the release tooling
#   ./dev.sh -m live      also hit the ABC Atlas API
set -euo pipefail
cd "$(dirname "$0")"

# The package needs Python >= 3.11. Left to itself `uv venv` takes whatever
# interpreter it finds first, which can be older, and the install then fails.
# Set UV_PYTHON to test another version, e.g. UV_PYTHON=3.13 ./dev.sh.
PY="${UV_PYTHON:-3.11}"
venv=packages/abc-client/.venv
if [ -x "$venv/bin/python" ] &&
   ! "$venv/bin/python" -c 'import sys; sys.exit(sys.version_info < (3, 11))'; then
  rm -rf "$venv"
fi
uv venv -q --allow-existing --python "$PY" "$venv"
uv pip install -q -e "packages/abc-client[test]" --python "$venv/bin/python"
"$venv/bin/python" -m pytest packages/abc-client "$@"
# The release tooling, against throwaway git repos.
"$venv/bin/python" -m pytest tests -q
python3 scripts/versions.py report --check docs/pins.md
if command -v claude >/dev/null; then
  claude plugin validate . && for p in plugins/*/; do claude plugin validate "$p"; done
fi
