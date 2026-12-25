"""The REST API: JSON over plain HTTP at /api/v1, for scripts. Its addresses
come from operations.py, and /api/v1 itself lists them."""

import re
from functools import partial

from flask import Blueprint, abort, jsonify, request

from ..errors import json_error
from ..validation import refuse
from . import arguments, tokens
from .operations import OPERATIONS, VERSION, Operation

bp = Blueprint("api", __name__)

NO_TOKEN = "Send an API token: Authorization: Bearer pd_... They are made in Settings > API tokens."
BAD_TOKEN = "This API token isn't one of this instance's. It may have been revoked."


def refused(message: str):
    """What anyone without a token gets, here and at /mcp."""
    answer, status = json_error(message, 401)
    answer.headers["WWW-Authenticate"] = 'Bearer realm="Punchdown"'
    return answer, status


def no_token() -> str:
    return BAD_TOKEN if request.headers.get("Authorization") else NO_TOKEN


def _given(operation: Operation, path: dict) -> dict:
    """The arguments, from the address and then the query or the body."""
    if operation.method == "GET":
        sent = arguments.from_address(operation.takes, request.args.to_dict())
    else:
        sent = request.get_json(silent=True) if request.get_data() else {}
        if not isinstance(sent, dict):
            refuse("Send the arguments as a JSON object.")
    return arguments.check(operation.takes, operation.required, sent | path)


def _run(operation: Operation, **path):
    token = tokens.bearer()
    if token is None:
        return refused(no_token())
    operation.refuse_unless(token)
    return jsonify(operation.does(_given(operation, path)))


def _add_routes() -> None:
    for operation in OPERATIONS.values():
        rule = re.sub(r"\{(\w+)\}", lambda m: f"<{'int:' * (m[1] == 'id')}{m[1]}>", operation.path)
        view = partial(_run, operation)
        bp.add_url_rule(rule, operation.name, view, methods=[operation.method])


_add_routes()


@bp.get(VERSION)
def contents():
    if tokens.bearer() is None:
        return refused(no_token())
    found = [
        {"does": o.description, "method": o.method, "path": o.path, "takes": o.schema}
        for o in OPERATIONS.values()
    ]
    return jsonify(operations=found)


@bp.route("/api/", defaults={"path": ""}, methods=["GET", "POST", "PUT", "PATCH", "DELETE"])
@bp.route("/api/<path:path>", methods=["GET", "POST", "PUT", "PATCH", "DELETE"])
def nothing(path):
    abort(404, description=f"There is nothing at /api/{path}. {VERSION} lists what there is.")
