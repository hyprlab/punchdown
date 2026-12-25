"""Tags: all of them, and what is under one, with the tags it goes with to
narrow by."""

from flask import Blueprint, abort, jsonify, request
from flask_login import login_required

from . import index, listing, shell, tagging
from .library import Asset, Document, Tag
from .models import db
from .security import editor_required
from .validation import json_body, refuse

bp = Blueprint("tags", __name__)


@bp.get("/tags")
@login_required
def all_tags():
    """Nested tags are shown under the first part of their name."""
    groups: dict[str, dict] = {}
    for name, count in sorted(tagging.counts().items()):
        root, _, rest = name.partition("/")
        group = groups.setdefault(root, {"name": root, "count": 0, "under": []})
        if rest:
            group["under"].append((name, rest, count))
        else:
            group["count"] = count
    most = max(
        [count for g in groups.values() for count in (g["count"], *(u[2] for u in g["under"]))], default=1
    )
    return shell.page("tags.html", groups=list(groups.values()), most=most)


@bp.get("/tags/<path:name>")
@login_required
def page(name):
    """Everything with a tag. ?with= narrows to what has other tags too."""
    also = [tag for tag in request.args.getlist("with") if tag]
    models = (Asset, Document)
    found = {m.type: m.live().filter(tagging.tagged(m, name)).all() for m in models}
    own = Tag.query.filter_by(name=name).first() is not None
    if not own and not any(found.values()):
        abort(404)
    for tag in also:
        found = {key: [r for r in rows if _has(r, tag)] for key, rows in found.items()}
    records = found["asset"] + found["document"]
    return shell.page(
        "tag.html",
        name=name,
        parents=["/".join(name.split("/")[: n + 1]) for n in range(name.count("/"))],
        also=also,
        assets=sorted(found["asset"], key=lambda r: r.name.lower()),
        documents=sorted(found["document"], key=lambda r: (not r.pinned, r.title.lower())),
        nested=[(tag, n) for tag, n in tagging.alongside(records) if tag.startswith(name + "/")],
        alongside=[(t, n) for t, n in _others(records, name) if t not in also][:16],
        view=listing.view_mode(),
        # It can be renamed only if it is a tag itself, not just the start of others.
        own=own,
    )


def _has(record, name: str) -> bool:
    return any(tag.name == name or tag.name.startswith(name + "/") for tag in record.tags)


def _others(records, name: str) -> list[tuple[str, int]]:
    return [(t, n) for t, n in tagging.alongside(records, name) if not t.startswith(name + "/")]


@bp.post("/tags")
@editor_required
def create():
    tag = tagging.make(json_body().get("name"))
    db.session.commit()
    return jsonify(ok=True, name=tag.name)


@bp.post("/tags/rename")
@editor_required
def rename():
    """Rename a tag and those nested in it, everywhere, in the text of
    documents too. A name in use joins the two."""
    data = json_body()
    old, new = tagging.clean(str(data.get("name") or "")), tagging.clean(str(data.get("new") or ""))
    if not new or len(new) > tagging.MAX_TAG:
        refuse("Give the tag a name with at least one letter in it.")
    changed = tagging.rename(old, new)
    index.put(*changed)
    tagging.sweep()
    db.session.commit()
    return jsonify(ok=True, name=new, count=len(changed))


@bp.post("/tags/delete")
@editor_required
def delete():
    """Take a tag off everything. The records stay, and so do their words:
    a #tag in a text becomes the word."""
    changed = tagging.rename(tagging.clean(str(json_body().get("name") or "")), "")
    index.put(*changed)
    tagging.sweep()
    db.session.commit()
    return jsonify(ok=True, count=len(changed))
