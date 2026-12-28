"""Importing from Hyprvolt: what each record becomes, what joins them, what
is said to be left out, and that trying or repeating an import is safe."""

import io

import pytest

from punchdown import files, hyprvolt, vault
from punchdown.library import Asset, Document, Upload

from .hyprvolt import KEY_TEXT, another, backup, export, tables


@pytest.fixture()
def bring(client, csrf, admin):
    def send(data: bytes, name="export.json", **fields):
        form = {"file": (io.BytesIO(data), name), **fields}
        return client.post("/import/hyprvolt", data=form, headers={"X-CSRF": csrf})

    return send


@pytest.fixture()
def imported(app, bring, tmp_path):
    """Everything in a backup, with its key."""
    resp = bring(backup(tmp_path), "backup.tar.gz", key=KEY_TEXT, save="1")
    assert resp.status_code == 200, resp.get_json()
    with app.test_request_context():
        yield resp.get_json()


def asset(name: str) -> Asset:
    return Asset.query.filter_by(name=name).one()


def document(title: str) -> Document:
    return Document.query.filter_by(title=title).one()


# ———— What each becomes ————


def test_a_server(imported):
    server = asset("pve1")
    assert server.kind == "server"
    assert server.details == {
        "maker": "Dell",
        "model": "R630",
        "serial": "7XK2",
        "bought": "2023-06-02",
        "form": "Rack mount",
        "cpu": "Xeon",
        "ram": "128",
        "storage": "2 x SSD\n4 x HDD",
        "asset_tag": "PD-1000",
        "power": "145",
        "os": "Proxmox",
        "status": "In use",
    }
    assert server.interfaces == [
        {"name": "", "ip": "10.0.20.5", "mac": "d0:94:66:4a:1b:20"},
        {"name": "eno2", "ip": "", "mac": "d0:94:66:04:a1:b2"},
    ]
    assert server.extras == [
        {"label": "Price", "value": "850.5"},
        {"label": "Rail kit", "value": "Yes"},
        {"label": "Location", "value": "Home › Rack 1"},
        {"label": "Rack position", "value": "U16"},
    ]
    assert [tag.name for tag in server.tags] == ["home-lab"]
    assert f"{server.created_at:%Y-%m-%d}" == "2026-03-01"


def test_the_password_comes_with_the_key(imported):
    (login,) = asset("pve1").credentials
    assert login.label == "iDRAC"
    assert (vault.decrypt(login.username), vault.decrypt(login.password)) == ("root", "calvin")


def test_other_kinds(imported):
    vm, switch = asset("docker1"), asset("sw-core")
    assert (vm.kind, vm.host.name) == ("vm", "pve1")
    assert vm.details == {"vmid": "101", "autostart": "Yes", "status": "Spare"}
    assert (switch.kind, switch.details["status"], switch.details["firmware"]) == (
        "switch",
        "Retired",
        "UniFi 7",
    )
    assert {"label": "Managed", "value": "Yes"} in switch.extras
    assert "Kind" not in [row["label"] for row in switch.extras]
    node = asset("node1")
    assert (node.details["platform"], node.details["cluster"], node.host.name) == (
        "Proxmox VE",
        "lab",
        "pve1",
    )
    assert asset("Servers subnet").details["vlan"] == "20"
    assert "````yaml" in asset("media").notes  # longer than the backticks in it
    assert "| [[docker1]] | 10.9 | a \\| b |" in asset("Jellyfin").notes
    assert "| @ | A | 203.0.113.4 |" in asset("example.net").notes


def test_what_has_no_kind_here_is_a_document(imported):
    assert "| Website | https://acme.example |" in document("Acme").body
    person = document("Dana").body
    assert "| Organization | Acme |" in person and "Ask for Dana." in person
    upgrade = document("Upgrade")
    assert "| Starts | 2026-12-26 22:00 |" in upgrade.body and "| Announced | Yes |" in upgrade.body
    assert "Back up." in upgrade.body and [tag.name for tag in upgrade.tags] == ["maintenance"]


# ———— What joins them ————


def test_links_and_files_point_here(imported):
    server, notes = asset("pve1"), document("Lab notes")
    assert notes.assets == [server]
    plan = Upload.query.filter_by(name="plan.png").one()
    assert notes.body == (
        f"On [[pve1]], `[[pve1]]`, [it](/assets/{server.id}) and [x](/e/33). "
        f"![Plan]({files.url_of(plan)}) ![Gone](/attachments/9/x.png)"
    )
    assert "[[Lab notes|the notes]] and gone." in server.notes
    assert "## Files\n\n- [manual.pdf](/files/" in server.notes
    assert document("Child").body == "Part of [[Lab notes]].\n\nText"
    assert (files.folder() / plan.token).read_bytes().endswith(b"plan")


def test_what_has_no_place_is_written_in_the_notes(imported):
    notes = asset("pve1").notes
    assert "- Powered by [[sw-core]] (port 8)" in notes and "Backs up" not in notes
    assert "| eno1 | [[sw-core]] 1 |  |  |" in notes and "| eno2 |  |  | spare |" in notes
    assert "| 1 | [[pve1]] eno1 | [[Servers]] |  |" in asset("sw-core").notes
    assert "- Made up [[pve1]]" in asset("docker1").notes
    assert "| 10.0.20.9 | 10.0.20.9 | odd |" in asset("Servers subnet").notes


def test_the_report(imported):
    made = {row["what"]: row["count"] for row in imported["made"]}
    assert made["Documents"] == 5 and made["Servers"] == 1 and made["Files"] == 2 and made["Passwords"] == 1
    assert imported["saved"] is True and imported["already"] == 0
    assert imported["left"] == [
        "Attached files: 1. They are missing from the backup.",
        "Restricted records: 1. Here, everyone who signs in can read everything.",
        "Locations: 2. Each is written on what is in it instead.",
        "IP addresses on no device and in no subnet: 1.",
        "Past backup runs: 2.",
    ]
    assert Document.query.filter(Document.title.in_(["Private", "Deleted"])).count() == 0


# ———— Trying, and again ————


def test_checking_a_file_changes_nothing(app, bring):
    report = bring(export()).get_json()
    assert report["total"] > 10 and report["saved"] is False
    assert "Attached files: 3. They are not in a JSON export: use a backup." in report["left"]
    assert "Passwords: a JSON export has none." in report["left"]
    with app.app_context():
        assert (Asset.query.count(), Document.query.count()) == (0, 0)
        assert not files.folder().exists() or not list(files.folder().iterdir())


def test_importing_again_adds_only_what_is_new(app, client, bring):
    bring(export(), save="1")
    with app.app_context():
        before = Asset.query.count(), Document.query.count()
    more = tables()
    more["entities"].append({**more["entities"][15], "id": 99, "name": "New page", "slug": "new-page"})
    more["document_bodies"].append({"entity_id": 99, "body": "About [[pve1]]", "parent": None})
    again = bring(export(**more), save="1").get_json()
    assert again["made"] == [{"what": "Documents", "count": 1}] and again["already"] == sum(before)
    with app.app_context():
        assert (Asset.query.count(), Document.query.count()) == (before[0], before[1] + 1)
    assert "New</mark>" in client.get("/search?q=new+page").get_data(as_text=True)


def test_a_second_hyprvolt_is_all_new(app, bring):
    first = bring(export(), save="1").get_json()
    second = bring(another(), save="1").get_json()
    assert second["already"] == 0 and second["made"] == first["made"]
    with app.app_context():
        assert Asset.query.filter_by(name="pve1").count() == 2


def test_restricted_records_only_when_asked(app, bring):
    report = bring(export(), restricted="1", save="1").get_json()
    assert not [line for line in report["left"] if line.startswith("Restricted")]
    with app.app_context():
        assert document("Private").body == "Secret"


def test_a_backup_without_its_key(bring, tmp_path):
    left = bring(backup(tmp_path), "b.tar.gz").get_json()["left"]
    assert "Passwords: give its secrets key to bring them." in left


# ———— What is refused ————


@pytest.mark.parametrize(
    "data",
    [
        b"",
        b"{}",
        b"{",
        b'{"format": "other", "tables": {}}',
        b'{"format": "hyprvolt-export", "tables": []}',
        b"\x1f\x8bno",
    ],
)
def test_a_file_that_is_not_hyprvolt_s(bring, data):
    assert bring(data).get_json() == {"error": hyprvolt.archive.WRONG}


def test_no_file(client, csrf, admin):
    resp = client.post("/import/hyprvolt", headers={"X-CSRF": csrf})
    assert resp.get_json() == {"error": "Choose the file from Hyprvolt."}


@pytest.mark.parametrize(
    "key, says", [("nonsense", "That is not a key"), ("x" * 43 + "=", "doesn't open the passwords")]
)
def test_a_wrong_key(bring, tmp_path, key, says):
    assert says in bring(backup(tmp_path), "b.tar.gz", key=key).get_json()["error"]


def test_a_database_too_large_to_take(bring, tmp_path, monkeypatch):
    monkeypatch.setattr(hyprvolt.archive, "MAX_DATABASE", 10)
    assert "larger than an import takes" in bring(backup(tmp_path)).get_json()["error"]


def test_it_is_in_the_settings(client, admin):
    assert 'id="hyprvolt-open"' in client.get("/").get_data(as_text=True)
    assert client.get("/import").status_code == 404


def test_what_the_file_has_wrong_is_no_obstacle(app, bring):
    """A time that isn't one, a MAC address that isn't one."""
    changed = tables()
    changed["entities"][2]["created_at"] = "yesterday"
    changed["network_ports"][0]["mac"] = "unknown"
    assert bring(export(**changed), save="1").status_code == 200
    with app.app_context():
        assert Asset.query.filter_by(name="pve1").one().created_at
