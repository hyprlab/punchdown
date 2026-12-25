"""Hardware and software: the lists, the form and what it refuses, the page
with everything about it, and the sign-ins."""

import re

import pytest

from punchdown.catalog import KINDS, find_kind
from punchdown.library import Asset, Credential
from punchdown.models import db

from .conftest import add, write


def html(client, url: str) -> str:
    resp = client.get(url)
    assert resp.status_code == 200, url
    return resp.get_data(as_text=True)


def saved(app, asset_id: int) -> dict:
    with app.app_context():
        asset = db.session.get(Asset, asset_id)
        return {
            "details": asset.details,
            "interfaces": asset.interfaces,
            "extras": asset.extras,
            "host": asset.host_id,
            "kind": asset.kind,
        }


# ———— The catalog and its forms ————


@pytest.mark.parametrize("kind", KINDS)
def test_every_kind_has_a_form_and_a_page(client, post, admin, kind):
    form = html(client, f"/assets/form?kind={kind}")
    for field in KINDS[kind].fields:
        assert f'="details.{field.key}"' in form, field.key
    asset = add(post, "Thing", kind)
    page = html(client, f"/assets/{asset}")
    assert KINDS[kind].label in page
    assert "Thing" in html(client, f"/{KINDS[kind].family}?view=list")


def test_servers_and_pcs_have_addresses_and_sign_ins(client, admin):
    for kind in ("server", "pc"):
        form = html(client, f"/assets/form?kind={kind}")
        assert "IP and MAC addresses" in form and "Sign-ins" in form


def test_kinds_are_found_by_their_names():
    assert find_kind("Servers").key == find_kind("server").key == "server"
    assert find_kind("nonsense") is None


def test_choosing_a_kind(client, admin):
    page = html(client, "/assets/new")
    assert page.index("Hardware") < page.index("Software")
    software = html(client, "/assets/new?family=software&name=Jellyfin")
    assert software.index(">Software<") < software.index(">Hardware<") and "name=Jellyfin" in software
    assert client.get("/assets/form?kind=nonsense").status_code == 404
    assert client.get("/assets/form").status_code == 404


# ———— Saving ————


def test_everything_a_form_sends(app, client, post, admin):
    host = add(post, "pve1")
    vm = add(
        post,
        "docker-01",
        "vm",
        details={"os": "Debian 13", "autostart": "Yes", "unknown": "dropped"},
        interfaces=[{"name": "eth0", "ip": "10.0.20.5", "mac": "BC-24-11-0A-3F-01"}, {"name": ""}, "junk"],
        extras=[{"label": "Pool", "value": "fast"}, {"label": "Empty", "value": ""}],
        host_id=host,
        tags=["docker"],
        notes="Rebuilt **twice**.",
    )
    assert saved(app, vm) == {
        "details": {"os": "Debian 13", "autostart": "Yes"},
        "interfaces": [{"name": "eth0", "ip": "10.0.20.5", "mac": "bc:24:11:0a:3f:01"}],
        "extras": [{"label": "Pool", "value": "fast"}],
        "host": host,
        "kind": "vm",
    }
    page = html(client, f"/assets/{vm}")
    assert "bc:24:11:0a:3f:01" in page and "Pool" in page and "<strong>twice</strong>" in page
    assert "docker-01" in html(client, f"/assets/{host}")


@pytest.mark.parametrize(
    "fields, error",
    [
        ({"kind": "nonsense"}, "Choose what kind of thing this is."),
        ({"name": " "}, "Give it a name."),
        ({"details": {"warranty": "soon"}}, "Warranty ends: enter a date."),
        ({"details": {"url": "pve1"}}, "Admin page: start the address with http:// or https://."),
        ({"details": {"ram": "lots"}}, "Memory: enter a number."),
        ({"details": {"status": "Lost"}}, "Status: choose one from the list."),
        ({"interfaces": [{"mac": "xyz"}]}, "xyz is not a MAC address: it has 12 digits from 0 to f."),
        ({"interfaces": [{"ip": "x"}] * 65}, "There can be at most 64 rows."),
        ({"extras": [{"value": "x"}]}, "Name each field of your own."),
        (
            {"credentials": [{"password": "x" * 4001}]},
            "A password can be at most 4000 characters.",
        ),
    ],
)
def test_what_is_refused(app, post, admin, fields, error):
    resp = post("/assets", {"name": "pve1", "kind": "server", **fields})
    assert resp.status_code == 400 and resp.get_json() == {"error": error}
    with app.app_context():
        assert Asset.query.count() == 0


def test_nothing_runs_on_itself(post, admin):
    top = add(post, "top")
    middle = add(post, "middle", "vm", host_id=top)
    below = add(post, "below", "service", host_id=middle)
    refused = post(f"/assets/{top}", {"name": "top", "host_id": below})
    assert refused.get_json() == {"error": "below already runs on top."}
    assert post(f"/assets/{top}", {"name": "top", "host_id": top}).status_code == 400


def test_saving_keeps_a_host_that_is_in_the_trash(app, post, admin):
    host = add(post, "pve1")
    vm = add(post, "vm", "vm", host_id=host)
    post(f"/records/asset/{host}/delete")
    post(f"/assets/{vm}", {"name": "vm", "host_id": None})
    assert saved(app, vm)["host"] == host
    post(f"/records/asset/{host}/restore")
    post(f"/assets/{vm}", {"name": "vm", "host_id": None})
    assert saved(app, vm)["host"] is None


def test_what_a_form_does_not_send_stays(app, post, admin):
    asset = add(post, interfaces=[{"ip": "10.0.0.1"}], credentials=[{"username": "root", "password": "x"}])
    post(f"/assets/{asset}", {"name": "renamed"})
    assert saved(app, asset)["interfaces"][0]["ip"] == "10.0.0.1"
    with app.app_context():
        assert Credential.query.count() == 1


def test_changing_kind_loses_nothing(client, post, admin):
    asset = add(post, details={"form": "Rack mount", "storage": "a\nb", "os": "Debian"}, host_id=None)
    form = html(client, f"/assets/{asset}/form?kind=switch")
    assert 'value="Form factor"' in form and 'value="Rack mount"' in form and 'value="a / b"' in form
    assert 'value="Debian"' in html(client, f"/assets/{asset}/form")


# ———— Sign-ins ————


def test_a_password_is_encrypted_and_never_in_a_page(app, client, post, admin):
    asset = add(post, credentials=[{"label": "SSH", "username": "root", "password": "hunter2-secret"}, {}])
    with app.app_context():
        login = Credential.query.one()
        assert "hunter2" not in login.password and "root" not in login.username
        login_id = login.id
    for url in (f"/assets/{asset}", f"/assets/{asset}/form", "/", "/search?q=hunter2"):
        assert "hunter2-secret" not in html(client, url)
    shown = post(f"/assets/{asset}/logins/{login_id}")
    assert shown.get_json() == {"ok": True, "password": "hunter2-secret"}
    assert post(f"/assets/{asset}/logins/99").status_code == 404


def test_a_saved_password_stays_when_the_field_is_empty(app, post, admin):
    asset = add(post, credentials=[{"username": "root", "password": "first"}, {"username": "gone"}])
    with app.app_context():
        kept = Credential.query.order_by(Credential.id).first().id
    post(f"/assets/{asset}", {"name": "pve1", "credentials": [{"id": kept, "username": "admin"}]})
    assert post(f"/assets/{asset}/logins/{kept}").get_json()["password"] == "first"
    with app.app_context():
        assert Credential.query.count() == 1


def test_an_account_that_only_reads_sees_no_sign_ins(client, post, second_user):
    asset = add(post, credentials=[{"label": "SSH", "username": "root-user", "password": "x"}])
    assert "root-user" in html(client, f"/assets/{asset}")
    page = html(second_user[0], f"/assets/{asset}")
    assert "root-user" not in page and "Sign-ins" not in page


# ———— What is about it ————


def test_the_page_leads_to_every_document_about_it(client, post, admin):
    server = add(post, "pve1")
    vm = add(post, "docker-01", "vm", host_id=server)
    service = add(post, "Jellyfin", "service", host_id=vm)
    write(post, "Replace a disk", assets=[server])
    write(post, "Transcoding", assets=[service, server])
    write(post, "Only the service", assets=[service, vm])
    write(post, "Mentions it", "Runs on [[pve1]].")
    page = html(client, f"/assets/{server}")
    own, _, below = page.partition("Documents connected to apps running on this server")
    assert "Replace a disk" in own and "Transcoding" in own and "Only the service" not in own
    assert below.count("Only the service") == 1 and "Mentions it" in below.partition("Linked from")[2]


KINDS_IN_WORDS = [
    ("nas", "NAS"),
    ("vm", "virtual machine"),
    ("stack", "Docker stack"),
    ("other_hardware", "hardware"),
]


@pytest.mark.parametrize(("kind", "words"), KINDS_IN_WORDS)
def test_what_runs_on_it_is_headed_by_its_kind(client, post, admin, kind, words):
    host = add(post, "pve1", kind)
    assert "Apps running on" not in html(client, f"/assets/{host}")
    add(post, "Jellyfin", "service", host_id=host)
    assert f"Apps running on this {words} <span>1</span>" in html(client, f"/assets/{host}")


def test_attaching_and_taking_off(client, post, admin):
    server, document = add(post), write(post, "Notes")
    url = f"/assets/{server}/documents"
    post(url, {"document_id": document})
    post(url, {"document_id": document})
    assert html(client, f"/assets/{server}?partial=1").count(">Notes</a>") == 1
    post(url, {"document_id": document, "attached": False})
    post(url, {"document_id": document, "attached": False})
    assert ">Notes</a>" not in html(client, f"/assets/{server}?partial=1")
    assert post(url, {}).status_code == 404


def test_the_lists(client, post, admin):
    add(post, "nas1", "nas", details={"status": "Spare"})
    add(post, "pve1", details={"maker": "Dell", "model": "R630"}, interfaces=[{"ip": "10.0.1.5"}])
    add(post, "Jellyfin", "service")
    hardware = html(client, "/hardware?partial=1")
    assert "nas1" in hardware and "Dell R630" in hardware and "10.0.1.5" in hardware and "Spare" in hardware
    assert "Jellyfin" not in hardware and "Jellyfin" in html(client, "/software?partial=1")
    only = html(client, "/hardware?partial=1&kind=nas")
    assert "nas1" in only and "R630" not in only
    assert "Add hardware" in html(client, "/hardware")


def test_a_date_reads_as_people_write_it(client, post, admin):
    asset = add(post, details={"warranty": "2027-03-14"})
    assert "Mar 14, 2027" in html(client, f"/assets/{asset}")


def test_changing_kind_keeps_a_choice_the_other_kind_lacks(client, post, admin):
    asset = add(post, details={"form": "Rack mount"})
    form = html(client, f"/assets/{asset}/form?kind=laptop")
    assert 'value="Form factor"' in form or "Rack mount" in form


def test_every_dropdown_has_its_choices(app, client, admin):
    """A kind without popular purposes of its own gets the general ones, and none is listed twice."""
    from punchdown import offers
    from punchdown.catalog import KINDS, choices

    assert set(choices.PURPOSES) <= set(KINDS)
    for key in KINDS:
        found = client.get(f"/assets/form?kind={key}").get_data(as_text=True)
        assert 'id="choices-purpose"' in found
        with app.app_context():
            found = offers.for_asset(KINDS[key], offers.Library())
        for name, offer in found.items():
            names = [option.label.lower() for group in offer.groups for option in group.options]
            assert len(names) == len(set(names)), (key, name)
            # A comma parts one from the next where several can be ticked.
            assert offer.single or not any("," in name for name in names), (key, name)


def test_a_purpose_of_ones_own_is_kept(client, post, admin):
    asset = add(post, "pve1", details={"purpose": "Virtual machines, VM Hypervisor"})
    assert "Virtual machines, VM Hypervisor" in html(client, f"/assets/{asset}")
    assert 'value="Virtual machines, VM Hypervisor"' in client.get(f"/assets/{asset}/form").get_data(
        as_text=True
    )


def chosen_tags(client, url):
    return re.findall(r'chipin" data-value="([^"]+)"', client.get(url).get_data(as_text=True))


def test_something_new_is_tagged_with_its_kind(client, post, admin):
    assert chosen_tags(client, "/assets/form?kind=server") == ["server"]
    assert chosen_tags(client, "/assets/form?kind=access_point") == ["access-point"]
    assert chosen_tags(client, "/assets/form?kind=other_hardware") == []
    # Only offered: one taken off stays off.
    asset = add(post, "pve1", tags=["rack"])
    assert chosen_tags(client, f"/assets/{asset}/form") == ["rack"]


def test_the_tag_of_its_kind_follows_the_kind(client, post, admin):
    asset = add(post, "box", tags=["rack", "server"])
    assert chosen_tags(client, f"/assets/{asset}/form?kind=nas") == ["rack", "nas"]
    assert chosen_tags(client, f"/assets/{asset}/form?kind=other_hardware") == ["rack"]
    plain = add(post, "other", tags=["rack"])
    assert chosen_tags(client, f"/assets/{plain}/form?kind=nas") == ["rack"]
