"""The MCP server, spoken to the way each generation of client does."""

import json

import pytest

from punchdown.api import answers, mcp
from punchdown.api.operations import OPERATIONS

from .test_tokens import call, make

NOW = mcp.MODERN[0]
VERSION = "io.modelcontextprotocol/protocolVersion"


@pytest.fixture()
def token(post, admin):
    return make(post, write=True)


@pytest.fixture()
def old(app, token):
    """A client from before 2026-07-28: a method and its params."""

    def send(method, expect=200, using=token, headers=None, **params):
        body = {"jsonrpc": "2.0", "id": 7, "method": method, "params": params}
        resp = call(app, using, "/mcp", "POST", json=body, headers=headers or {})
        assert resp.status_code == expect, resp.get_data(as_text=True)
        assert resp.get_json()["id"] == 7
        return resp.get_json()

    return send


@pytest.fixture()
def new(app, token):
    """A client of today. more replaces headers; None leaves one out."""

    def send(method, expect=200, version=NOW, more=None, **params):
        headers = {"MCP-Protocol-Version": version, "Mcp-Method": method}
        if "name" in params:
            headers["Mcp-Name"] = params["name"]
        headers = {name: value for name, value in (headers | (more or {})).items() if value is not None}
        body = {
            "jsonrpc": "2.0",
            "id": "a",
            "method": method,
            "params": {**params, "_meta": {VERSION: version}},
        }
        resp = call(app, token, "/mcp", "POST", json=body, headers=headers)
        assert resp.status_code == expect, resp.get_data(as_text=True)
        return resp.get_json()

    return send


# ———— Both generations ————


@pytest.mark.parametrize("asked, given", [(v, v) for v in mcp.LEGACY] + [("1999-01-01", mcp.LEGACY[0])])
def test_saying_hello(old, asked, given):
    result = old("initialize", protocolVersion=asked, capabilities={})["result"]
    assert result["protocolVersion"] == given and result["capabilities"] == {"tools": {}}
    assert result["serverInfo"]["name"] == "punchdown" and "describe_kind" in result["instructions"]
    assert old("ping")["result"] == {}


def test_discovering(new):
    result = new("server/discover")["result"]
    assert result["supportedVersions"][0] == NOW and result["resultType"] == "complete"
    assert result["cacheScope"] == "private" and result["ttlMs"] > 0
    assert result["_meta"]["io.modelcontextprotocol/serverInfo"]["version"]


def test_the_tools(old, new):
    listed = old("tools/list")["result"]["tools"]
    assert [tool["name"] for tool in listed] == list(OPERATIONS)
    assert new("tools/list")["result"]["tools"] == listed
    by_name = {tool["name"]: tool for tool in listed}
    assert by_name["search"]["annotations"]["readOnlyHint"] is True
    assert by_name["delete_asset"]["annotations"]["destructiveHint"] is True
    assert by_name["create_asset"]["inputSchema"]["required"] == ["name", "kind"]
    assert all(tool["inputSchema"]["additionalProperties"] is False for tool in listed)


def test_using_them(old, new):
    made = old("tools/call", name="create_asset", arguments={"name": "pve1", "kind": "server"})["result"]
    assert made["isError"] is False and made["structuredContent"]["details"]["hostname"] == "pve1"
    assert json.loads(made["content"][0]["text"]) == made["structuredContent"]
    found = new("tools/call", name="search", arguments={"query": "pve"})["result"]
    assert found["structuredContent"]["found"][0]["name"] == "pve1" and found["resultType"] == "complete"
    assert new("tools/call", name="whoami")["result"]["structuredContent"]["assets"] == 1


def test_a_refusal_is_an_answer(old):
    result = old("tools/call", name="get_asset", arguments={"id": 99})["result"]
    assert result == {
        "content": [{"type": "text", "text": "There is no hardware or software with id 99."}],
        "isError": True,
    }
    result = old("tools/call", name="get_asset", arguments={"name": "x"})["result"]
    assert result["isError"] and "no argument called name. This takes id." in result["content"][0]["text"]


def test_a_token_that_only_reads(old, post):
    reader = make(post)
    names = [tool["name"] for tool in old("tools/list", using=reader)["result"]["tools"]]
    assert "get_asset" in names and "create_asset" not in names
    result = old("tools/call", using=reader, name="create_document", arguments={"title": "x"})["result"]
    assert result["isError"] and "only reads" in result["content"][0]["text"]


def test_nothing_is_saved_by_what_is_refused(old):
    made = old("tools/call", name="create_asset", arguments={"name": "a", "kind": "vm"})["result"]
    one = made["structuredContent"]["id"]
    bad = {"id": one, "name": "b", "interfaces": [{"mac": "zz"}]}
    assert old("tools/call", name="update_asset", arguments=bad)["result"]["isError"]
    after = old("tools/call", name="get_asset", arguments={"id": one})["result"]["structuredContent"]
    assert (after["name"], after["version"]) == ("a", 1)


# ———— What isn't a request ————


@pytest.mark.parametrize(
    "params, words", [({"name": "nope"}, "no tool called nope"), ({}, "no tool called None")]
)
def test_a_tool_there_is_none_of(old, params, words):
    error = old("tools/call", **params)["error"]
    assert error["code"] == -32602 and words in error["message"]


def test_arguments_that_are_no_object(old):
    assert old("tools/call", name="whoami", arguments=[1])["error"]["code"] == -32602


def test_a_method_there_is_none_of(old, new):
    assert old("resources/list")["error"]["code"] == -32601
    assert new("initialize", expect=404)["error"]["code"] == -32601


@pytest.mark.parametrize(
    "body, code",
    [
        ("nonsense", -32700),
        ("[]", -32600),
        ("{}", -32600),
        ("5", -32600),
        ('{"jsonrpc": "2.0", "id": 1}', -32600),
        ('{"jsonrpc": "2.0", "id": 1, "method": "ping", "params": []}', -32602),
    ],
)
def test_what_is_not_a_message(app, token, body, code):
    resp = call(app, token, "/mcp", "POST", data=body, content_type="application/json")
    assert resp.status_code == 400 and resp.get_json()["error"]["code"] == code


def test_a_notification_gets_no_answer(app, token):
    body = {"jsonrpc": "2.0", "method": "notifications/initialized"}
    resp = call(app, token, "/mcp", "POST", json=body)
    assert resp.status_code == 202 and resp.data == b""


def test_only_post(app, token):
    for method in ("GET", "DELETE"):
        resp = call(app, token, "/mcp", method)
        assert resp.status_code == 405 and resp.headers["Allow"] == "POST"


@pytest.mark.parametrize(
    "origin, status", [("https://evil.example", 403), ("null", 403), ("http://localhost", 200)]
)
def test_a_page_of_another_site(old, app, token, origin, status):
    body = {"jsonrpc": "2.0", "id": 1, "method": "ping"}
    assert call(app, token, "/mcp", "POST", json=body, headers={"Origin": origin}).status_code == status


def test_a_bug_is_logged_and_says_nothing(old, monkeypatch, caplog):
    def broken(_query):
        raise RuntimeError("the inside")

    monkeypatch.setattr(answers, "parse", broken)
    error = old("tools/call", expect=500, name="search", arguments={"query": "x"})["error"]
    assert error == {"code": -32603, "message": "Something went wrong on the server."}
    assert "the inside" in caplog.text


# ———— The headers of today's ————


@pytest.mark.parametrize(
    "more",
    [
        {"MCP-Protocol-Version": None},
        {"MCP-Protocol-Version": "2025-11-25"},
        {"Mcp-Method": None},
        {"Mcp-Method": "tools/list"},
        {"Mcp-Name": None},
        {"Mcp-Name": "search"},
        {"Mcp-Name": "=?base64?%%?="},
    ],
)
def test_headers_that_say_something_else(new, more):
    error = new("tools/call", expect=400, more=more, name="whoami")["error"]
    assert error["code"] == -32020 and "Header mismatch" in error["message"]


def test_a_name_in_base64(new):
    assert new("tools/call", more={"Mcp-Name": "=?base64?d2hvYW1p?="}, name="whoami")["result"]


def test_a_version_from_the_future(new, old):
    error = new("tools/list", expect=400, version="2099-01-01")["error"]
    assert error["code"] == -32022 and error["data"]["requested"] == "2099-01-01"
    assert error["data"]["supported"][0] == NOW
    # Said only in the header, which the message then doesn't bear out.
    assert old("tools/list", 400, headers={"MCP-Protocol-Version": "2099-01-01"})["error"]["code"] == -32020
