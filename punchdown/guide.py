"""The setup guide: a page for each part of the library, which says how it
works and has the real forms to fill it with. It opens after the first-run
setup and waits in the admin's sidebar until it is finished or skipped; after
that Settings > About has it."""

from typing import NamedTuple

from flask import Blueprint, abort, redirect, request, url_for
from flask_login import current_user

from . import main, markdown, numbering, shell
from .catalog import KINDS, of_family
from .library import Asset, Document
from .models import get_setting, set_setting
from .query import quoted
from .security import editor_required

bp = Blueprint("guide", __name__, url_prefix="/start")

SETTING = "guide"
OPEN = "open"
SHOWN = 6
WRITE_ABOUT = 4

# What most homelabs have, to choose without a search.
COMMON = {
    "hardware": ("server", "nas", "pc", "sbc", "router", "switch", "access_point", "ups"),
    "software": ("service", "stack", "container", "vm", "hypervisor", "network", "domain", "backup"),
}
# What other things usually run on.
HOSTS = ("server", "nas", "pc", "sbc", "vm", "container", "hypervisor")

EXAMPLE = """Runs on [[{name}]]. #backup

- [x] Copy the settings
- [ ] Try a restore

```sh
systemctl status backup
```"""


class Step(NamedTuple):
    key: str
    label: str
    title: str


STEPS = (
    Step("basics", "How it works", "How it fits together"),
    Step("bring", "Bring it in", "Bring in what you already have"),
    Step("hardware", "Hardware", "Add your hardware"),
    Step("software", "Software", "Add what runs on it"),
    Step("documents", "Documents", "Write it down"),
    Step("find", "Find it", "Find it again"),
)


def begin() -> None:
    set_setting(SETTING, OPEN)


def waiting() -> bool:
    """Whether it is still to be finished, for the sidebar."""
    return current_user.is_admin and get_setting(SETTING) == OPEN


def steps() -> list[Step]:
    """Only an admin can import or connect."""
    return [step for step in STEPS if step.key != "bring" or current_user.is_admin]


@bp.get("")
@bp.get("/<key>")
@editor_required
def page(key="basics"):
    shown = steps()
    at = next((n for n, step in enumerate(shown) if step.key == key), None)
    if at is None:
        abort(404)
    return shell.page(
        f"guide/{key}.html",
        steps=shown,
        step=shown[at],
        at=at,
        before=shown[at - 1] if at else None,
        after=shown[at + 1] if at + 1 < len(shown) else None,
        **(CONTEXT[key]() if key in CONTEXT else {}),
    )


@bp.post("")
@editor_required
def finish():
    """Finished or skipped: out of the sidebar, and on to the dashboard."""
    if waiting():
        set_setting(SETTING, "done")
    return redirect(url_for("main.index"))


# ———— What each step shows ————


def _family(family: str) -> dict:
    keys = [kind.key for kind in of_family(family)]
    added = Asset.live().filter(Asset.kind.in_(keys)).order_by(Asset.created_at.desc(), Asset.id.desc())
    return {
        "common": [KINDS[key] for key in COMMON[family]],
        "added": added.limit(SHOWN).all(),
        "total": added.count(),
    }


def _hardware() -> dict:
    return _family("hardware") | {"next_tag": numbering.upcoming()}


def _hosts() -> list[Asset]:
    """The newest things something can run on."""
    query = Asset.live().filter(Asset.kind.in_(HOSTS))
    return query.order_by(Asset.created_at.desc(), Asset.id.desc()).limit(SHOWN).all()


def _software() -> dict:
    hosts = _hosts()
    # The newest, until another is chosen or, with 0, none.
    chosen = request.args.get("host", hosts[0].id if hosts else 0, type=int)
    return _family("software") | {"hosts": hosts, "host": next((h.id for h in hosts if h.id == chosen), None)}


def _documents() -> dict:
    assets, running = main.what_runs_where()
    hosts = _hosts()
    source = EXAMPLE.format(name=hosts[0].name if hosts else "Server name")
    documents = Document.live()
    return {
        "write": main.unwritten(assets, running)[:WRITE_ABOUT],
        "running": running,
        "source": source,
        "example": markdown.render(source).html,
        "added": documents.order_by(Document.created_at.desc(), Document.id.desc()).limit(SHOWN).all(),
        "total": documents.count(),
    }


def _find() -> dict:
    hosts = _hosts()
    host = hosts[0].name if hosts else "server name"
    return {
        "searches": [
            (quoted("on", host), f"What is written about {host} and what runs on it"),
            ("tag:backup", "Everything with a tag"),
            ("type:document", "Documents, hardware or software"),
            ("edited:7d", "Changed in the last 7 days"),
        ]
    }


CONTEXT = {
    "hardware": _hardware,
    "software": _software,
    "documents": _documents,
    "find": _find,
}
