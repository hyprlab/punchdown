"""The REST API: every operation, as a script would use it."""

import pytest

from punchdown.api.operations import OPERATIONS

from .conftest import add, write
from .test_tokens import call, make


@pytest.fixture()
def api(app, post, admin):
    """api("GET /assets", kind="vm"): the answer, or its error and status."""
    token = make(post, write=True)

    def send(address, expect=200, **given):
        method, _space, path = address.partition(" ")
        sent = {"query_string": given} if method == "GET" else {"json": given}
        resp = call(app, token, f"/api/v1{path}", method, **sent)
        assert resp.status_code == expect, resp.get_json()
        return resp.get_json() if expect == 200 else resp.get_json()["error"]

    return send


def test_what_there_is(api):
    listed = {(o["method"], o["path"]) for o in api("GET ")["operations"]}
    assert len(listed) == len(OPERATIONS) and ("PATCH", "/api/v1/assets/{id}") in listed
    assert "lists what there is" in api("GET /nothing", 404)


def test_whose_token_it_is(api):
    me = api("GET /me")
    assert (me["app"], me["user"], me["role"], me["assets"]) == ("Punchdown", "Ada", "admin", 0)


def test_kinds(api):
    kinds = {row["kind"]: row for row in api("GET /kinds")["kinds"]}
    assert kinds["server"]["family"] == "hardware" and kinds["vm"]["family"] == "software"
    fields = {row["field"]: row for row in api("GET /kinds/server")["details"]}
    assert fields["status"]["options"][0] == "In use" and fields["ram"]["unit"] == "GB"
    assert "2026-03-14" in fields["bought"]["takes"]
    assert api("GET /kinds/Virtual%20machine")["kind"] == "vm"
    assert "The kinds are server" in api("GET /kinds/toaster", 400)


def test_adding_hardware_fills_in_what_the_form_does(api):
    found = api("POST /assets", name="Zoë's NAS", kind="nas", tags=["rack"], details={"ram": 16})
    assert found["details"] == {"hostname": "zoes-nas", "ram": "16", "asset_tag": "PD-1000"}
    assert found["tags"] == ["nas", "rack"] and found["version"] == 1
    assert found["url"].endswith(f"/assets/{found['id']}") and found["url"].startswith("http://")
    assert (
        api("POST /assets", name="x", kind="nas", details={"hostname": "box"})["details"]["hostname"] == "box"
    )


def test_changing_only_what_is_sent(api):
    host = api("POST /assets", name="pve1", kind="server")["id"]
    guest = api("POST /assets", name="Plex", kind="vm", runs_on=host, notes="Films", pinned=True)
    assert guest["runs_on"] == {"id": host, "name": "pve1"} and guest["pinned"]
    path = f"PATCH /assets/{guest['id']}"
    row = {"name": "eth0", "ip": "10.0.0.5", "mac": "AA-BB-CC-00-11-22"}
    changed = api(path, details={"ram": "8"}, interfaces=[row], extras=[{"label": "VMID", "value": "101"}])
    assert changed["interfaces"] == [{"name": "eth0", "ip": "10.0.0.5", "mac": "aa:bb:cc:00:11:22"}]
    assert changed["notes"] == "Films" and changed["runs_on"]["id"] == host and changed["version"] == 2
    assert changed["address"] == "10.0.0.5" and changed["extras"] == [{"label": "VMID", "value": "101"}]
    cleared = api(path, details={"ram": ""}, runs_on=0, pinned=False)
    assert "ram" not in cleared["details"] and cleared["runs_on"] is None and not cleared["pinned"]
    assert cleared["interfaces"] == changed["interfaces"] and cleared["extras"] == changed["extras"]
    assert api(f"GET /assets/{host}")["runs_here"] == []


def test_another_kind_keeps_its_values(api):
    one = api("POST /assets", name="box", kind="server", details={"cpu": "Intel N100"})
    found = api(f"PATCH /assets/{one['id']}", kind="switch")
    assert found["kind"] == "switch" and found["tags"] == ["switch"]
    assert {"label": "CPU", "value": "Intel N100"} in found["extras"]


def test_a_sign_in_is_named_and_no_more(app, api, post):
    asset = add(
        post,
        credentials=[{"label": "SSH", "username": "root-user", "password": "hunter2"}, {"username": "b"}],
    )
    found = api(f"GET /assets/{asset}")
    assert found["sign_ins"] == ["SSH", "Sign-in"]
    assert "root-user" not in str(found) and "hunter2" not in str(found)
    assert "no argument called credentials" in api(f"PATCH /assets/{asset}", 400, credentials=[])
    assert api(f"PATCH /assets/{asset}", notes="x")["sign_ins"] == ["SSH", "Sign-in"]


def test_documents_connect_what_they_link_to(api):
    pve, nas = (api("POST /assets", name=name, kind="server")["id"] for name in ("pve1", "nas"))
    found = api("POST /documents", title="Backups", body="From [[pve1]] #nightly", tags=["backup"])
    assert [a["name"] for a in found["assets"]] == ["pve1"] and found["tags"] == ["backup", "nightly"]
    path = f"PATCH /documents/{found['id']}"
    # Taken off on purpose, it stays off; one linked now is added.
    assert api(path, asset_ids=[])["assets"] == []
    changed = api(path, body="From [[pve1]] to [[nas]]")
    assert [a["id"] for a in changed["assets"]] == [nas] and changed["tags"] == ["backup"]
    assert api(path, asset_ids=[pve], title="Backup plan", pinned=True)["name"] == "Backup plan"
    assert api(f"GET /assets/{pve}")["documents"] == [{"id": found["id"], "name": "Backup plan"}]
    linked = api(f"GET /assets/{nas}")["linked_from"]
    assert linked == [{"type": "document", "id": found["id"], "name": "Backup plan"}]


def test_a_new_title_takes_its_links_along(api):
    one = api("POST /documents", title="Old name")["id"]
    other = api("POST /documents", title="Other", body="See [[Old name]]")["id"]
    api(f"PATCH /documents/{one}", title="New name")
    assert api(f"GET /documents/{other}")["body"] == "See [[New name]]"


def test_an_older_version_is_refused(api):
    one = api("POST /documents", title="A")
    path = f"PATCH /documents/{one['id']}"
    assert api(path, body="x", version=1)["version"] == 2
    assert "changed somewhere else" in api(path, 409, body="y", version=1)
    assert api(f"GET /documents/{one['id']}")["body"] == "x"


@pytest.mark.parametrize(
    "what, given", [("documents", {"title": "A"}), ("assets", {"name": "A", "kind": "vm"})]
)
def test_the_trash(api, what, given):
    one = api(f"POST /{what}", **given)["id"]
    assert api(f"DELETE /{what}/{one}") == {"deleted": "A", "id": one, "restorable_for_days": 30}
    assert "There is no" in api(f"GET /{what}/{one}", 404) and api(f"GET /{what}")["found"] == []
    assert api(f"POST /{what}/{one}/restore")["name"] == "A"
    assert "in the trash" in api(f"POST /{what}/{one}/restore", 404)


def test_lists(api):
    host = api("POST /assets", name="pve1", kind="server")["id"]
    for n in range(3):
        api("POST /assets", name=f"vm{n}", kind="vm", runs_on=host, tags=["net/lab"])
    doc = api("POST /documents", title="On it", asset_ids=[host], tags=["net"])["id"]

    def names(address, **given):
        return [row["name"] for row in api(address, **given)["found"]]

    assert names("GET /assets") == ["pve1", "vm0", "vm1", "vm2"]
    assert names("GET /assets", family="hardware") == names("GET /assets", kind="Server") == ["pve1"]
    assert names("GET /assets", runs_on=host, tag="net") == ["vm0", "vm1", "vm2"]
    page = api("GET /assets", limit=2, page=2)
    assert (page["page"], page["more"], len(page["found"])) == (2, False, 2)
    assert api("GET /assets", limit=2)["more"] is True
    assert names("GET /documents", asset_id=host, tag="net") == ["On it"]
    assert names("GET /documents", asset_id=doc + 99) == []


def test_search(api, post):
    api("POST /documents", title="Restore Proxmox", body="Boot from the stick, then <b>restore</b>.")
    api("POST /assets", name="pve1", kind="server")
    found = api("GET /search", query="proxmox")["found"]
    assert [(row["type"], row["name"]) for row in found] == [("document", "Restore Proxmox")]
    excerpt = api("GET /search", query="stick")["found"][0]["excerpt"]
    assert "Boot from the stick" in excerpt and "<mark>" not in excerpt
    assert api("GET /search", query="kind:server")["found"][0]["name"] == "pve1"
    assert api("GET /search", query="proxmix")["did_you_mean"] == "proxmox"


def test_tags(api, post):
    write(post, "A", "About #net/vlan", tags=["old"])
    assert api("GET /tags")["tags"] == [{"tag": "net/vlan", "records": 1}, {"tag": "old", "records": 1}]
    renamed = api("POST /tags/rename", tag="#net/vlan", new="Net/Lan")
    assert renamed == {"tag": "net/lan", "was": "net/vlan", "records_changed": 1}
    assert api("POST /tags/rename", tag="old", new="New")["tag"] == "new"
    assert api("POST /tags/remove", tag="new") == {"tag": None, "was": "new", "records_changed": 1}
    assert "There is no tag" in api("POST /tags/remove", 404, tag="new")
    assert "at least one letter" in api("POST /tags/rename", 400, tag="net/lan", new="12")


@pytest.mark.parametrize(
    "address, given, error",
    [
        ("POST /assets", {}, "name, kind is required."),
        ("POST /assets", {"name": "a", "kind": None}, "kind is required."),
        ("POST /assets", {"name": 5, "kind": "vm"}, "name must be text."),
        ("POST /assets", {"name": "a", "kind": "vm", "runs_on": True}, "runs_on must be a whole number."),
        ("POST /assets", {"name": "a", "kind": "vm", "runs_on": 2**70}, "runs_on must be a whole number."),
        ("POST /assets", {"name": "a", "kind": "vm", "tags": "x"}, "tags must be a list."),
        ("POST /assets", {"name": "a", "kind": "vm", "tags": [1]}, "Everything in tags must be text."),
        ("POST /assets", {"name": "a", "kind": "vm", "details": {"ram": "lots"}}, "Memory: enter a number."),
        ("POST /assets", {"name": "a", "kind": "vm", "details": {"ram": {}}}, "Memory must be text."),
        ("GET /assets", {"family": "furniture"}, "family must be one of hardware, software."),
        ("GET /assets", {"limit": 500}, "limit must be between 1 and 200."),
        ("GET /assets", {"page": "two"}, "page must be a whole number."),
        ("GET /me", {"x": 1}, "There is no argument called x. This takes nothing."),
    ],
)
def test_wrong_arguments_say_what_is_wrong(api, address, given, error):
    assert api(address, 400, **given) == error


def test_more_that_is_refused(app, api, post):
    assert "Server has no field called colour. Its fields are status, purpose" in api(
        "POST /assets", 400, name="a", kind="server", details={"colour": "red"}
    )
    assert "no hardware or software with id 99" in api("POST /assets", 404, name="a", kind="vm", runs_on=99)
    assert "no hardware or software with id 99" in api("POST /documents", 404, title="a", asset_ids=[99])
    token = make(post, write=True)
    for body in ("[1]", "nonsense"):
        resp = call(app, token, "/api/v1/documents", "POST", data=body, content_type="application/json")
        assert resp.get_json() == {"error": "Send the arguments as a JSON object."}
