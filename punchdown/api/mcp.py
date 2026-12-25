"""The MCP server at /mcp, so an assistant can read and write the library.

Streamable HTTP: a POST with one JSON-RPC message gets one JSON answer. No
tool needs a stream or a session, so there are neither. Two generations of the
protocol are spoken: since 2026-07-28 each request says its version in _meta
and repeats what matters in headers; before that a client says hello with
initialize. The tools are operations.py's.
"""

import base64
import binascii
import json
import logging

from flask import Blueprint, Response, current_app, jsonify, request

from ..models import db
from ..validation import Refused
from . import arguments, rest, tokens
from .operations import OPERATIONS

bp = Blueprint("mcp", __name__)
log = logging.getLogger(__name__)

MODERN = ("2026-07-28",)
LEGACY = ("2025-11-25", "2025-06-18", "2025-03-26", "2024-11-05")
META = "io.modelcontextprotocol/"
INVALID, NO_METHOD, BAD_PARAMS, INTERNAL, PARSE = -32600, -32601, -32602, -32603, -32700
HEADER_MISMATCH, NO_VERSION = -32020, -32022
KEEP_MS = 300_000  # how long a client may go without asking for the tools again

INSTRUCTIONS = """Punchdown documents a homelab. An asset is one piece of hardware or software (a \
server, a switch, a virtual machine, a service) with the fields of its kind; a document is a page of \
Markdown about any number of assets. Tags connect both.

Search before you add something: it may be there already. Before you create or change an asset, \
describe_kind says which details its kind has. In a document, [[Name]] links to an asset or another \
document and connects it, and #word is a tag. Ids are per type: asset 12 and document 12 are not the same.

Usernames and passwords can't be read or saved here, so never write one into a note or a document. \
What is deleted stays in the trash for 30 days; joining and removing tags can't be undone."""


class Problem(Exception):
    """A JSON-RPC error, and the status it is sent with."""

    def __init__(self, code: int, message: str, status: int = 200, **data):
        super().__init__(message)
        self.status = status
        self.error = {"code": code, "message": message} | ({"data": data} if data else {})


# ———— What it answers ————


def _server() -> dict:
    from .. import __version__

    return {"name": "punchdown", "title": current_app.config["APP_NAME"], "version": __version__}


def _hello(params: dict, _token) -> dict:
    asked = params.get("protocolVersion")
    return {
        "protocolVersion": asked if asked in LEGACY else LEGACY[0],
        "capabilities": {"tools": {}},
        "serverInfo": _server(),
        "instructions": INSTRUCTIONS,
    }


def _discover(_params: dict, _token) -> dict:
    return {
        "supportedVersions": [*MODERN, *LEGACY],
        "capabilities": {"tools": {}},
        "instructions": INSTRUCTIONS,
        "ttlMs": KEEP_MS,
        "cacheScope": "private",
    }


def _tools(_params: dict, token) -> dict:
    """Only those the token may use."""
    found = [
        {
            "name": o.name,
            "title": o.title,
            "description": o.description,
            "inputSchema": o.schema,
            "annotations": {
                "readOnlyHint": not o.writes,
                "destructiveHint": o.destructive,
                "openWorldHint": False,
            },
        }
        for o in OPERATIONS.values()
        if token.may_write or not o.writes
    ]
    return {"tools": found, "ttlMs": KEEP_MS, "cacheScope": "private"}


def _call(params: dict, token) -> dict:
    """What a tool answers. A refusal is an answer too: the assistant reads
    why and can try again."""
    name, given = params.get("name"), params.get("arguments") or {}
    operation = OPERATIONS.get(name) if isinstance(name, str) else None
    if operation is None:
        raise Problem(BAD_PARAMS, f"There is no tool called {name}.")
    if not isinstance(given, dict):
        raise Problem(BAD_PARAMS, "arguments must be an object.")
    try:
        operation.refuse_unless(token)
        found = operation.does(arguments.check(operation.takes, operation.required, given))
    except Refused as refused:
        db.session.rollback()
        return {"content": [{"type": "text", "text": refused.message}], "isError": True}
    said = json.dumps(found, ensure_ascii=False)
    return {"content": [{"type": "text", "text": said}], "structuredContent": found, "isError": False}


SHARED = {"tools/list": _tools, "tools/call": _call}
METHODS = {
    True: {"server/discover": _discover, **SHARED},
    False: {"initialize": _hello, "ping": lambda _params, _token: {}, **SHARED},
}


# ———— Which generation is asking ————


def _check_modern(method: str, params: dict, version) -> None:
    """The headers have to say what the message says."""
    said = {"MCP-Protocol-Version": version, "Mcp-Method": method}
    if method == "tools/call":
        said["Mcp-Name"] = params.get("name")
    for header, value in said.items():
        sent = _decoded(request.headers.get(header))
        if sent is None or sent != value:
            raise Problem(HEADER_MISMATCH, f"Header mismatch: {header} is {sent!r}, not {value!r}.", 400)
    if version not in MODERN:
        supported = [*MODERN, *LEGACY]
        raise Problem(NO_VERSION, "Unsupported protocol version", 400, supported=supported, requested=version)


def _decoded(value: str | None) -> str | None:
    if value is None or not (value.startswith("=?base64?") and value.endswith("?=")):
        return value
    try:
        return base64.b64decode(value[9:-2], validate=True).decode()
    except (binascii.Error, UnicodeDecodeError):
        return None


def _read() -> dict:
    try:
        message = json.loads(request.get_data())
    except ValueError:
        raise Problem(PARSE, "That isn't JSON.", 400) from None
    if isinstance(message, list):
        raise Problem(INVALID, "Send one message at a time, not a batch.", 400)
    known = isinstance(message, dict) and message.get("jsonrpc") == "2.0"
    if not known or not isinstance(message.get("method"), str):
        raise Problem(INVALID, "That isn't a JSON-RPC 2.0 request.", 400)
    if not isinstance(message.get("params", {}), dict):
        raise Problem(BAD_PARAMS, "params must be an object.", 400)
    return message


def _answer(message: dict, token) -> dict:
    method, params = message["method"], message.get("params", {})
    meta = params.get("_meta")
    version = meta.get(f"{META}protocolVersion") if isinstance(meta, dict) else None
    # One this server has never heard of is told so the modern way.
    modern = (version or request.headers.get("MCP-Protocol-Version") or LEGACY[0]) not in LEGACY
    if modern:
        _check_modern(method, params, version)
    does = METHODS[modern].get(method)
    if does is None:
        raise Problem(NO_METHOD, f"There is no method called {method}.", 404 if modern else 200)
    result = does(params, token)
    return (
        result | {"resultType": "complete", "_meta": {f"{META}serverInfo": _server()}} if modern else result
    )


def _same_site() -> bool:
    """A browser says which page is asking. Another site's has no business
    here, even through a name that resolves to this server."""
    origin = request.headers.get("Origin")
    return origin is None or origin.partition("://")[2] == request.host


@bp.post("/mcp")
def endpoint():
    if not _same_site():
        return Response("Another site can't use this.", status=403, mimetype="text/plain")
    token = tokens.bearer()
    if token is None:
        return rest.refused(rest.no_token())
    message: dict = {}
    try:
        message = _read()
        if "id" not in message:
            return Response(status=202)  # a notification: nothing to say back
        return jsonify(jsonrpc="2.0", id=message["id"], result=_answer(message, token))
    except Problem as problem:
        error, status = problem.error, problem.status
    except Exception:
        log.exception("an MCP request failed")
        db.session.rollback()
        error, status = {"code": INTERNAL, "message": "Something went wrong on the server."}, 500
    return jsonify(jsonrpc="2.0", id=message.get("id"), error=error), status


@bp.route("/mcp", methods=["GET", "DELETE"])
def no_stream():
    return Response(
        "Only POST is answered here.", status=405, mimetype="text/plain", headers={"Allow": "POST"}
    )
