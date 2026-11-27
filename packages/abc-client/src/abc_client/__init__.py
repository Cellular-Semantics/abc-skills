"""abc-client: read cell-type evidence out of the Allen Brain Cell (ABC) Atlas.

No browser, no authentication, no file download -- everything goes through the
public, undocumented GraphQL endpoint behind knowledge.brain-map.org/abcatlas.

Agents should use the `abc-atlas` CLI rather than importing this package; the
CLI is the supported interface and its JSON output has stable field names.
"""
from importlib import metadata as _metadata

from .errors import AbcError
from .transport import GraphQLClient

# Read from the installed distribution metadata rather than duplicated here, so
# `--version` cannot drift from pyproject.toml.
try:
    __version__ = _metadata.version("abc-client")
except _metadata.PackageNotFoundError:  # running from a source tree, not installed
    __version__ = "0+unknown"

__all__ = ["AbcError", "GraphQLClient", "__version__"]
