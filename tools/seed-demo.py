#!/usr/bin/env python3
"""Fill an empty instance with a made-up homelab: for screenshots, the README's
included (tools/screenshots.py), and trying things out.

    DATA_DIR=/tmp/demo .venv/bin/python tools/seed-demo.py

It signs in through the app's own API, as a person would, so what it makes is
what the app makes. It refuses an instance that already has an account. The
logos are fetched as they are in the app; one that can't be had is left out.
"""

import sys
from datetime import timedelta
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from punchdown import create_app  # noqa: E402
from punchdown.library import Asset, Document  # noqa: E402
from punchdown.models import db, utcnow  # noqa: E402
from tools.demo.documents import DOCUMENTS  # noqa: E402
from tools.demo.hardware import HARDWARE  # noqa: E402
from tools.demo.software import SOFTWARE  # noqa: E402

EMAIL, PASSWORD = "demo@example.com", "punchdown-demo"
PINNED = ("Restore a virtual machine", "atlas", "tank")


class Client:
    def __init__(self, app):
        self.http = app.test_client()
        self.http.get("/setup")
        self._keep_token()

    def _keep_token(self) -> None:
        with self.http.session_transaction() as session:
            self.csrf = session.get("_csrf", "")

    def ask(self, url: str, **data):
        answer = self.http.post(url, json=data, headers={"X-CSRF": self.csrf})
        self._keep_token()
        return answer

    def post(self, url: str, **data) -> dict:
        answer = self.ask(url, **data)
        if answer.status_code != 200:
            sys.exit(f"{url}: {answer.get_json().get('error')} {data.get('name') or data.get('title') or ''}")
        return answer.get_json()

    def logo(self, name: str) -> str:
        answer = self.ask("/artwork/use", source=name) if name else None
        if answer is None or answer.status_code == 200:
            return answer.get_json()["icon"] if answer else ""
        print(f"Without a logo: {name}")
        return ""


def signed_in(app) -> Client:
    client = Client(app)
    client.post("/setup", username=EMAIL, password=PASSWORD, name="Sam Rivera")
    client.http.get("/")
    client._keep_token()
    client.ask("/start")  # past the guide
    return client


def seed(app) -> dict[str, int]:
    """Make the account and the library. Returns the assets' ids by name."""
    client, ids = signed_in(app), {}
    for asset in HARDWARE + SOFTWARE:
        sent = {key: value for key, value in asset.items() if key not in ("host", "logo", "days")}
        sent |= {"host_id": ids.get(asset.get("host")), "icon": client.logo(asset.get("logo", ""))}
        ids[asset["name"]] = client.post("/assets", **sent)["id"]
        if asset["name"] in PINNED:
            client.post(f"/records/asset/{ids[asset['name']]}/pin", pinned=True)
    for document in DOCUMENTS:
        about = [ids[name] for name in document["about"]]
        sent = {key: document[key] for key in ("title", "body", "tags")}
        made = client.post("/docs", **sent, assets=about)
        if document["title"] in PINNED:
            client.post(f"/records/document/{made['id']}/pin", pinned=True)
    with app.app_context():
        age(Asset.name, HARDWARE + SOFTWARE)
        age(Document.title, DOCUMENTS)
        db.session.commit()
    return ids


def age(column, records: list[dict]) -> None:
    """Edited when the demo says, not all of it just now."""
    for record in records:
        when = utcnow() - timedelta(days=record["days"])
        model, name = column.class_, record.get("name") or record["title"]
        db.session.execute(db.update(model).where(column == name).values(updated_at=when, created_at=when))


if __name__ == "__main__":
    made = seed(create_app())
    print(f"Made {len(made)} assets. Sign in as {EMAIL} with the password {PASSWORD}.")
