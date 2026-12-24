#!/usr/bin/env python3
"""Fill an empty instance with a small homelab: for screenshots, the visual
baselines and trying things out.

    DATA_DIR=/tmp/demo .venv/bin/python tools/seed-demo.py

It signs in through the app's own API, as a person would, so what it makes is
what the app makes. It refuses an instance that already has an account.
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from punchdown import create_app  # noqa: E402
from tools.demo_content import ASSETS, DOCUMENTS, PINNED  # noqa: E402

EMAIL, PASSWORD = "demo@example.com", "punchdown-demo"


class Client:
    def __init__(self, app):
        self.http = app.test_client()
        self.http.get("/setup")
        with self.http.session_transaction() as session:
            self.csrf = session["_csrf"]

    def post(self, url: str, **data) -> dict:
        answer = self.http.post(url, json=data, headers={"X-CSRF": self.csrf})
        body = answer.get_json()
        if answer.status_code != 200:
            sys.exit(f"{url}: {body.get('error')} {data.get('name') or data.get('title') or ''}")
        with self.http.session_transaction() as session:
            self.csrf = session.get("_csrf", self.csrf)
        return body


def seed(app) -> dict[str, int]:
    """Make the account and the library. Returns the assets' ids by name."""
    client = Client(app)
    client.post("/setup", username=EMAIL, password=PASSWORD, name="Demo")
    client.http.get("/")
    with client.http.session_transaction() as session:
        client.csrf = session["_csrf"]
    ids: dict[str, int] = {}
    for asset in ASSETS:
        host = ids.get(asset.pop("host", ""))
        ids[asset["name"]] = client.post("/assets", **asset, host_id=host)["id"]
    for document in DOCUMENTS:
        about = [ids[name] for name in document.pop("about", [])]
        made = client.post("/docs", **document, assets=about)
        if document["title"] in PINNED:
            client.post(f"/records/document/{made['id']}/pin", pinned=True)
    for name in PINNED:
        if name in ids:
            client.post(f"/records/asset/{ids[name]}/pin", pinned=True)
    return ids


if __name__ == "__main__":
    made = seed(create_app())
    print(f"Made {len(made)} assets. Sign in as {EMAIL} with the password {PASSWORD}.")
