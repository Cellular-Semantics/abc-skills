import io
import json
import urllib.error

import pytest

from abc_client import transport
from abc_client.errors import AbcError
from abc_client.transport import GraphQLClient


class Resp(io.BytesIO):
    def __enter__(self):
        return self

    def __exit__(self, *a):
        return False


def client():
    return GraphQLClient(min_interval=0, log=lambda m: None)


def test_returns_data(monkeypatch):
    monkeypatch.setattr(transport.urllib.request, "urlopen",
                        lambda *a, **k: Resp(json.dumps({"data": {"x": 1}}).encode()))
    assert client().call("op", {}, "query") == {"x": 1}


def test_graphql_errors_raise_with_the_server_message(monkeypatch):
    """With introspection off, the error text is the only schema documentation
    there is, so it must reach the user intact."""
    body = {"errors": [{"message": 'Cannot query field "foo" on type "CellTypeTaxon".'}]}
    monkeypatch.setattr(transport.urllib.request, "urlopen",
                        lambda *a, **k: Resp(json.dumps(body).encode()))
    with pytest.raises(AbcError, match='op: Cannot query field "foo"'):
        client().call("op", {}, "query")


def test_http_400_with_a_graphql_body_is_an_answer_not_a_fault(monkeypatch):
    body = json.dumps({"errors": [{"message": "Variable $take expects Long"}]}).encode()

    def raise_400(*a, **k):
        raise urllib.error.HTTPError("u", 400, "Bad Request", {}, io.BytesIO(body))

    monkeypatch.setattr(transport.urllib.request, "urlopen", raise_400)
    with pytest.raises(AbcError, match="expects Long"):
        client().call("op", {}, "query")


def test_retries_transient_errors(monkeypatch):
    monkeypatch.setattr(transport.time, "sleep", lambda s: None)
    attempts = iter([503, None])

    def flaky(*a, **k):
        code = next(attempts)
        if code:
            raise urllib.error.HTTPError("u", code, "x", {}, io.BytesIO(b""))
        return Resp(json.dumps({"data": {"ok": True}}).encode())

    monkeypatch.setattr(transport.urllib.request, "urlopen", flaky)
    assert client().call("op", {}, "query") == {"ok": True}
