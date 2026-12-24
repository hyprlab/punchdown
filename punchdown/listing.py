"""One page of a list: its order, its view (cards or rows) and what comes
after it, all read from the URL. Documents, hardware, software, a tag and
search all list through here."""

from dataclasses import dataclass

from flask import request
from flask_login import current_user

from .models import VIEWS, int_setting


@dataclass
class Listing:
    records: list
    page: int
    has_more: bool
    view: str
    sort: str = ""


def page_size() -> int:
    return int_setting("items_per_page", 40)


def page_number() -> int:
    return max(1, request.args.get("page", type=int) or 1)


def view_mode() -> str:
    view = request.args.get("view") or current_user.view_mode
    return view if view in VIEWS else "cards"


def choice(name: str, allowed, default: str) -> str:
    value = request.args.get(name)
    return value if value in allowed else default


def of(query, sorts: dict) -> Listing:
    """This page of a query. sorts is {key: (label, columns)}, the first the
    default; pinned records lead whatever the order."""
    model = query.column_descriptions[0]["entity"]
    sort, page, size = choice("sort", sorts, next(iter(sorts))), page_number(), page_size()
    ordered = query.order_by(model.pinned.desc(), *sorts[sort][1], model.id.desc())
    rows = ordered.limit(size + 1).offset((page - 1) * size).all()
    return Listing(rows[:size], page, len(rows) > size, view_mode(), sort)
