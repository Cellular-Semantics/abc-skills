"""GraphQL transport for the Allen Brain Knowledge Platform: pacing, retries,
and error surfacing.

Every request in this package goes through GraphQLClient.call, so the minimum
interval set here paces all code paths.

Requests are deliberately serial. This is an unauthenticated, undocumented
public endpoint; do not add concurrency.
"""
from __future__ import annotations

import json
import ssl
import sys
import time
import urllib.error
import urllib.request

import certifi

from .errors import AbcError

#: The backend behind knowledge.brain-map.org/abcatlas. Found by recording the
#: page's network traffic; there is no published API documentation.
GRAPHQL_URL = "https://bkp-server-prod.aibs-bmp-prod.net/graphql"

RETRY_CODES = (429, 500, 502, 503, 504)


def ssl_context() -> ssl.SSLContext:
    """certifi rather than the system store: some Python builds and CI images
    cannot read the macOS keychain, and then fail with CERTIFICATE_VERIFY_FAILED."""
    return ssl.create_default_context(cafile=certifi.where())


class GraphQLClient:
    """Paced, retrying client for the ABC Atlas GraphQL endpoint.

    Tests substitute a stub with the same `call(op, variables, query)` signature.
    """

    def __init__(self, url: str = GRAPHQL_URL, min_interval: float = 0.25,
                 timeout: float = 180.0, attempts: int = 4, log=None):
        self.url = url
        self.min_interval = min_interval
        self.timeout = timeout
        self.attempts = attempts
        self.log = log if log is not None else (lambda msg: print(msg, file=sys.stderr))
        self._ctx = ssl_context()
        self._last_call = 0.0
        self.n_requests = 0

    def _wait(self) -> None:
        gap = self.min_interval - (time.monotonic() - self._last_call)
        if gap > 0:
            time.sleep(gap)
        self._last_call = time.monotonic()

    def call(self, op: str, variables: dict, query: str) -> dict:
        """POST one operation and return its `data`.

        Unlike CAP, nothing here treats a GraphQL error as signal: introspection
        is off, so an error almost always means a query body has drifted from the
        server's schema. It is raised with the server's message, which names the
        field or argument that no longer exists.
        """
        self._wait()
        self.n_requests += 1
        body = {"operationName": op, "variables": variables, "query": query}
        req = urllib.request.Request(
            self.url, data=json.dumps(body).encode(),
            headers={"content-type": "application/json",
                     "accept": "application/graphql-response+json,application/json;q=0.9"})
        for attempt in range(self.attempts):
            last = attempt == self.attempts - 1
            try:
                with urllib.request.urlopen(req, context=self._ctx, timeout=self.timeout) as r:
                    payload = json.load(r)
                break
            except urllib.error.HTTPError as e:
                # Apollo answers a schema mismatch with HTTP 400 and a JSON body;
                # that is a real answer, not a transient fault.
                if e.code == 400:
                    try:
                        payload = json.load(e)
                    except ValueError:
                        payload = None
                    if payload is not None:
                        break
                if e.code in RETRY_CODES and not last:
                    backoff = float(e.headers.get("retry-after") or 0) or 2 ** attempt * 2
                    self.log(f"  HTTP {e.code} on {op}, retrying in {backoff:.0f}s")
                    time.sleep(backoff)
                    self._last_call = time.monotonic()
                    continue
                detail = e.read()[:300].decode(errors="replace")
                raise AbcError(f"HTTP {e.code} from ABC Atlas GraphQL: {detail}") from e
            except (urllib.error.URLError, TimeoutError) as e:
                if not last:
                    self.log(f"  {e} on {op}, retrying")
                    time.sleep(2 ** attempt * 2)
                    continue
                raise AbcError(f"Network error talking to ABC Atlas GraphQL: {e}") from e
        else:  # pragma: no cover
            raise AbcError(f"{op} exhausted {self.attempts} attempts")
        if payload.get("errors"):
            msg = "; ".join(e.get("message", "")[:200] for e in payload["errors"][:3])
            raise AbcError(f"{op}: {msg}")
        return payload.get("data") or {}
