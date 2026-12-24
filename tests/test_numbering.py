"""Asset tags given to new hardware."""

import pytest

from punchdown import numbering
from punchdown.library import Asset
from punchdown.models import db


@pytest.fixture()
def add(app, post, admin):
    def add(kind="server", url="/assets", **data):
        made = post(url, {"name": "Thing", "kind": kind, **data})
        assert made.status_code == 200, made.get_json()
        with app.app_context():
            return db.session.get(Asset, made.get_json()["id"]).details.get("asset_tag")

    return add


def scheme(prefix="PD-", number=1000, digits=4) -> dict:
    return {"prefix": prefix, "next": number, "digits": digits}


def test_new_hardware_counts_up_from_1000(client, add):
    assert "PD-1000 when saved" in client.get("/assets/form?kind=server").get_data(as_text=True)
    assert [add(), add("switch"), add(url="/guide")] == ["PD-1000", "PD-1001", "PD-1002"]
    assert "PD-1003 when saved" in client.get("/assets/form?kind=nas").get_data(as_text=True)


def test_software_has_none(add):
    assert add("service") is None
    assert add() == "PD-1000"


def test_a_tag_of_ones_own_is_kept_and_skipped(client, add):
    assert add(details={"asset_tag": "pd-1000"}) == "pd-1000"
    assert "PD-1001 when saved" in client.get("/assets/form?kind=server").get_data(as_text=True)
    assert [add(), add()] == ["PD-1001", "PD-1002"]


def test_a_refused_save_uses_no_number(post, add):
    assert post("/assets", {"name": "", "kind": "server"}).status_code == 400
    bad = {"name": "x", "kind": "server", "interfaces": [{"mac": "zz"}]}
    assert post("/assets", bad).status_code == 400
    assert add() == "PD-1000"


def test_an_edit_gives_no_tag(app, client, post, add):
    add()
    post("/assets/1", {"name": "Thing", "kind": "server", "details": {}})
    with app.app_context():
        assert "asset_tag" not in db.session.get(Asset, 1).details
    assert "when saved" not in client.get("/assets/1/form").get_data(as_text=True)
    assert add() == "PD-1001"  # the first number isn't given again


def test_a_scheme_of_ones_own(client, post, add):
    assert add() == "PD-1000"
    assert post("/labels/numbering", scheme("LAB/", 7, 3)).get_json()["next"] == "LAB/007"
    assert [add(), add()] == ["LAB/007", "LAB/008"]
    page = client.get("/").get_data(as_text=True)
    assert 'value="LAB/"' in page and "LAB/009" in page
    assert post("/labels/numbering", scheme("", 9999)).get_json()["next"] == "9999"
    assert [add(), add()] == ["9999", "10000"]


@pytest.mark.parametrize("wrong", [{"number": -1}, {"number": None}, {"digits": 0}, {"prefix": "x" * 21}])
def test_a_scheme_that_is_wrong_changes_nothing(app, post, admin, wrong):
    assert post("/labels/numbering", scheme(**{"prefix": "NEW-", **wrong})).status_code == 400
    with app.app_context():
        assert numbering.scheme() == scheme()


def test_only_an_admin_sets_it(second_user, admin):
    other, token = second_user
    refused = other.post("/labels/numbering", json=scheme(), headers={"X-CSRF": token})
    assert refused.status_code == 403
