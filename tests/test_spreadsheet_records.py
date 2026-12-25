"""The records a spreadsheet becomes, and what is done with those that are
here already."""

import pytest

from punchdown import vault
from punchdown.library import Asset, Document

from .conftest import add, token_for, write

LIST = """Device Name,Type,Manufacturer,Model,IP Address,MAC,Memory (MB),Purchase Date,Status,Location,Runs on,Username,Password,Notes,Storage,Groups
pve1,Server,Dell,PowerEdge R730,10.0.1.5/24,AA-BB-CC-DD-EE-01,65536,03/15/2022,Active,Rack 1,,root,hunter2!!,Main box,"2x 1TB NVMe, 4 TB HDD","lab, prod"
core,PoE switch,Ubiquiti,USW-24,10.0.1.2,,,2023-01-05,in stock,Closet,,,,,,
plex,VM,,,10.0.1.91,,4096,,running,,pve1,,,"Media",,
"""  # noqa: E501


def named(name) -> Asset:
    return Asset.live().filter_by(name=name).one()


# ———— Making the records ————


def test_a_list_becomes_records(app, client, bring_csv):
    report = bring_csv(LIST)
    assert report["total"] == 3 and report["notes"] == [] and report["asks"] == []
    assert {"what": "Sign-ins", "count": 1} in report["made"] and report["url"].startswith("/hardware")
    with app.app_context():
        pve1, plex = named("pve1"), named("plex")
        assert pve1.kind == "server" and pve1.notes == "Main box"
        assert pve1.details == {
            "hostname": "pve1",
            "maker": "Dell",
            "model": "PowerEdge R730",
            "ram": "64",
            "bought": "2022-03-15",
            "status": "In use",
            "storage": "2 × 1 TB NVMe\n4 TB HDD",
            "asset_tag": "PD-1000",
        }
        assert pve1.interfaces == [{"name": "", "ip": "10.0.1.5/24", "mac": "aa:bb:cc:dd:ee:01"}]
        assert pve1.extras == [{"label": "Location", "value": "Rack 1"}]
        assert [tag.name for tag in pve1.tags] == ["lab", "prod", "server"]
        assert vault.decrypt(pve1.credentials[0].password) == "hunter2!!"
        assert named("core").details["status"] == "Spare" and named("core").details["asset_tag"] == "PD-1001"
        assert plex.kind == "vm" and plex.host is pve1
    assert "PowerEdge" in client.get("/search?q=PowerEdge").get_data(as_text=True)


def test_trying_it_keeps_nothing(app, send_csv):
    assert send_csv(LIST).get_json()["total"] == 3
    with app.app_context():
        assert Asset.query.count() == 0


def test_what_does_not_fit_is_kept_and_said(app, bring_csv):
    text = "Name,Kind,IP,MAC,RAM,Bought,Host,Status\nx1,VM,,nonsense,64 GB DDR4,soon,nowhere,Weird\n,VM,1.1.1.1,,,,,\n"
    columns = ["name", "kind", "ip", "mac", "f:ram", "extra", "host", "f:status"]
    report = bring_csv(text, {"columns": columns})
    said = " ".join(note["text"] for note in report["notes"])
    assert all(word in said for word in ("no name", "not a MAC address", "called nowhere", "fit Status"))
    assert next(note["row"] for note in report["notes"] if note["name"] == "x1") == 2
    with app.app_context():
        asset = named("x1")
        own = {row["label"]: row["value"] for row in asset.extras}
        assert asset.details["ram"] == "64"
        assert own == {
            "Bought": "soon",
            "MAC": "nonsense",
            "RAM": "64 GB DDR4",
            "Status": "Weird",
            "Host": "nowhere",
        }


def test_dates_that_could_be_either_are_asked_about(send_csv, bring_csv, app):
    text = "Name,Bought\npve1,03/04/2024\n"
    assert send_csv(text, {"kind": "server"}, url="/import/csv/columns").get_json()["dates"]
    bring_csv(text, {"kind": "server", "columns": ["name", "f:bought"], "dates": "dmy"})
    with app.app_context():
        assert named("pve1").details["bought"] == "2024-04-03"


def test_words_no_list_knows_are_asked_about(app, bring_csv):
    text = "Name,Type,Status\na,Appliance,Weird\nb,Junk,Active\nc,Server,Active\nd,,Active\n"
    plan = {"columns": ["name", "kind", "f:status"]}
    kinds, status = bring_csv(text, {**plan, "answers": {"1": {"Junk": "-"}}})["asks"]
    assert {row["text"]: row["answer"] for row in kinds["values"]} == {
        "Appliance": "other_hardware",
        "Junk": "-",
        "": "other_hardware",
    }
    assert kinds["field"] == "Kind" and status["values"] == [{"text": "Weird", "count": 1, "answer": ""}]
    answers = {"1": {"Appliance": "nas", "Junk": "-", "": "pc"}, "2": {"Weird": "Spare"}}
    report = bring_csv(text, {**plan, "answers": answers, "same": "add"})
    assert any("as you chose" in note["text"] for note in report["notes"])
    with app.app_context():
        assert Asset.query.filter_by(kind="nas", name="a").one().details["status"] == "Spare"
        assert (
            Asset.query.filter_by(kind="pc", name="d").count() == 1
            and not Asset.query.filter_by(name="b").count()
        )


def test_several_columns_for_one_field(app, bring_csv):
    text = (
        "Make,Model,LAN IP,IPMI IP,MAC,NIC,Purpose,Use,Bought,Date purchased,"
        "Comment,Remarks,Admin password,Root password\n"
        'Dell,R730,10.0.1.5,10.0.1.6,"aabbccddee01,aabbccddee02",eno1,Backups,Media,2024-01-02,2025-01-02,One,Two,a,b\n'
    )
    plan = {
        "kind": "server",
        "columns": ["f:maker", "f:model", "ip", "ip", "mac", "port", "f:purpose", "f:purpose"],
    }
    plan["columns"] += ["f:bought", "f:bought", "notes", "notes", "password", "password"]
    bring_csv(text, plan)
    with app.app_context():
        asset = named("Dell R730")
        assert asset.interfaces == [
            {"name": "eno1", "ip": "10.0.1.5", "mac": "aa:bb:cc:dd:ee:01"},
            {"name": "IPMI IP", "ip": "10.0.1.6", "mac": "aa:bb:cc:dd:ee:02"},
        ]
        assert asset.details["purpose"] == "Backups, Media" and asset.details["bought"] == "2024-01-02"
        assert asset.notes == "**Comment:** One\n\n**Remarks:** Two"
        assert [login.label for login in asset.credentials] == ["Admin password", "Root password"]


def test_a_kind_without_addresses_or_sign_ins(app, bring_csv):
    text = f"Name,Type,IP,CPU,User,Long\np1,Patch panel,10.0.1.9,Xeon,root,{'y' * 600}\ns1,Server,,,{'u' * 300},\n"
    plan = {"columns": ["name", "kind", "ip", "f:cpu", "username", "extra"]}
    said = [note["text"] for note in bring_csv(text, plan)["notes"]]
    assert "Patch panel has no sign-ins, so its sign-in is left out" in said and "too long" in " ".join(said)
    with app.app_context():
        panel = named("p1")
        assert panel.interfaces == [] and panel.credentials == [] and "**Long:** yyy" in panel.notes
        assert {"label": "IP", "value": "10.0.1.9"} in panel.extras and {
            "label": "CPU",
            "value": "Xeon",
        } in panel.extras


def test_nothing_runs_on_itself(app, bring_csv):
    text = "Name,Kind,Host\na,VM,b\nb,VM,a\nc,Server,a\n"
    report = bring_csv(text, {"columns": ["name", "kind", "host"]})
    assert [note["text"][:14] for note in report["notes"]] == ["It can't run o"] * 2
    with app.app_context():
        assert named("a").host is named("b") and named("b").host is None and named("c").host is None


def test_the_same_name_twice_is_said(bring_csv):
    report = bring_csv("Name\nx\nx\n", {"kind": "server", "headed": True})
    assert report["total"] == 2 and "in the file 2 times" in report["notes"][0]["text"]


# ———— What is here already ————

HAVE = """Name,CPU,RAM,Location,IP,User,Password,Notes,Tags,Host
pve1,Xeon,64,Rack 2,10.0.1.7,root,new,From the file,lab,
"""
WHAT = ["name", "f:cpu", "f:ram", "extra", "ip", "username", "password", "notes", "tags", "skip"]


@pytest.fixture()
def here(post, admin):
    return add(
        post,
        "PVE1",
        details={"cpu": "Ryzen"},
        extras=[{"label": "location", "value": "Rack 1"}, {"label": "Rack", "value": "7"}],
        interfaces=[{"ip": "10.0.1.5"}],
        credentials=[{"label": "", "username": "root", "password": "old"}],
        notes="",
        tags=["mine"],
    )


@pytest.mark.parametrize(
    "same, cpu, place, password, changed",
    [
        ("skip", "Ryzen", "Rack 1", "old", 0),
        ("fill", "Ryzen", "Rack 1", "old", 1),
        ("over", "Xeon", "Rack 2", "new", 1),
    ],
)
def test_one_that_is_here(app, bring_csv, here, same, cpu, place, password, changed):
    plan = {"kind": "server", "columns": WHAT, "same": same}
    report = bring_csv(HAVE, plan)
    assert (report["total"], report["changed"], report["matches"]) == (0, changed, 1)
    assert report["rows"][0]["state"] == ("changed" if changed else "same")
    with app.app_context():
        asset = Asset.query.one()
        assert asset.name == "PVE1" and asset.details["cpu"] == cpu and asset.extras[0]["value"] == place
        assert vault.decrypt(asset.credentials[0].password) == password and len(asset.credentials) == 1
        if changed:
            assert asset.details["ram"] == "64" and asset.notes == "From the file" and asset.version == 2
            assert [row["ip"] for row in asset.interfaces] == ["10.0.1.5", "10.0.1.7"]
            assert [tag.name for tag in asset.tags] == ["lab", "mine"]
    # The same file again has nothing to change.
    again = bring_csv(HAVE, plan)
    assert (again["changed"], again["already"]) == (0, 1)


def test_adding_one_that_is_here_again(app, bring_csv, here):
    assert bring_csv(HAVE, {"kind": "server", "columns": WHAT, "same": "add"})["total"] == 1
    with app.app_context():
        assert Asset.query.count() == 2


def test_a_new_sign_in_joins_those_here(app, bring_csv, here):
    bring_csv("Name,User,Password\npve1,sam,x\n", {"kind": "server", "same": "fill"})
    with app.app_context():
        assert [vault.peek(login.username) for login in Asset.query.one().credentials] == ["root", "sam"]


# ———— Documents ————


def test_documents(app, post, bring_csv):
    add(post, "pve1")
    text = 'Title,Body,Tags,About\nBackups,"# How\n\nNightly #cron","runbook","pve1, nowhere"\n'
    report = bring_csv(text, {"kind": "document"})
    assert report["made"] == [{"what": "Documents", "count": 1}] and report["url"].startswith("/docs")
    assert "Nothing here is called nowhere" in report["notes"][0]["text"]
    with app.app_context():
        document = Document.query.one()
        assert document.body == "# How\n\nNightly #cron" and [a.name for a in document.assets] == ["pve1"]
        assert [tag.name for tag in document.tags] == ["cron", "runbook"]


def test_a_document_that_is_here(app, post, admin, bring_csv):
    write(post, "Backups", "Old #cron", tags=["mine"])
    text = "Title,Text,Tags\nbackups,New,lab\n"
    assert bring_csv(text, {"kind": "document", "same": "fill"})["changed"] == 1
    with app.app_context():
        assert Document.query.one().body == "Old #cron"
    bring_csv(text, {"kind": "document", "same": "over"})
    with app.app_context():
        document = Document.query.one()
        assert document.body == "New" and {tag.name for tag in document.tags} == {"lab", "mine"}


# ———— Undoing ————


def test_undoing_an_import(app, post, bring_csv, here):
    batch = bring_csv(HAVE + "pve2,,,,,,,,,\n", {"kind": "server", "columns": WHAT, "same": "fill"})["batch"]
    assert post("/import/csv/undo", {"batch": batch}).get_json()["count"] == 1
    with app.app_context():
        assert [asset.name for asset in Asset.live()] == ["PVE1"]
    assert post("/import/csv/undo", {"batch": batch}).status_code == 404
    assert post("/import/csv/undo").status_code == 404


def test_only_an_admin_imports(second_user):
    other, _token = second_user
    for url in ("/import/csv", "/import/csv/columns", "/import/csv/undo"):
        assert other.post(url, headers={"X-CSRF": token_for(other)}).status_code == 403
