"""Settings > Tags: tags made before anything has them, and what becomes of them."""

import pytest

from punchdown import tagging
from punchdown.library import Tag

from .conftest import add, write


def names(app) -> dict:
    with app.app_context():
        return tagging.everything()


def test_a_tag_waits_to_be_used(app, client, post, admin):
    assert post("/tags", {"name": "#Off Site/Backup"}).get_json() == {"ok": True, "name": "off-site/backup"}
    assert names(app) == {"off-site/backup": 0}
    # A save forgets tags nothing has. This one stays, and is offered.
    document = write(post, tags=["other"])
    write(post)
    assert names(app) == {"off-site/backup": 0, "other": 1}
    found = client.get("/suggest/tag?q=off").get_json()["found"]
    assert [row["value"] for row in found] == ["off-site/backup"]
    assert "off-site/backup" in client.get("/docs/form").get_data(as_text=True)
    assert client.get("/tags/off-site/backup").status_code == 200
    # Another is gone with the last record that has it.
    post(f"/docs/{document}", {"title": "Notes", "tags": []})
    assert names(app) == {"off-site/backup": 0}


@pytest.mark.parametrize("name, status", [("", 400), (None, 400), ("12", 400), ("x" * 81, 400), ("one", 409)])
def test_a_tag_that_is_refused(post, admin, name, status):
    write(post, tags=["one"])
    assert post("/tags", {"name": name}).status_code == status


def test_one_made_twice_is_refused(post, admin):
    post("/tags", {"name": "one"})
    refused = post("/tags", {"name": "One"})
    assert refused.status_code == 409 and refused.get_json()["error"] == "There is a tag called one already."


def test_renaming_and_removing_one_nothing_has(app, post, admin):
    for name in ("net", "net/vlan", "spare"):
        post("/tags", {"name": name})
    post("/tags/rename", {"name": "net", "new": "network"})
    assert names(app) == {"network": 0, "network/vlan": 0, "spare": 0}
    post("/tags/delete", {"name": "network"})
    assert names(app) == {"spare": 0, "vlan": 0}  # one nested in it stands on its own


def test_joining_one_nothing_has_with_one_in_use(app, post, admin):
    add(post, tags=["prod"])
    post("/tags", {"name": "production"})
    post("/tags/rename", {"name": "prod", "new": "production"})
    assert names(app)["production"] == 1 and "prod" not in names(app)
    with app.app_context():
        assert Tag.query.filter_by(name="production").one().kept


def test_the_section_is_for_editors(client, post, second_user):
    post("/tags", {"name": "spare"})
    assert 'data-tag="spare"' in client.get("/").get_data(as_text=True)
    assert 'id="tag-list"' not in second_user[0].get("/").get_data(as_text=True)
