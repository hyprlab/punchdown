"""Drives: rows in the form, text in the record, and back again."""

import pytest

from punchdown import drives


@pytest.mark.parametrize(
    ("line", "row"),
    [
        ("2 × 1 TB NVMe, mirrored", ("2", "1 TB", "NVMe", "mirrored", "")),
        (
            "2 × 1 TB NVMe, Mirrored, VMs; used, 2023; ok",
            ("2", "1 TB", "NVMe", "Mirrored, VMs", "used, 2023; ok"),
        ),
        ("4 x 1.92tb SSD, RAIDZ1 (VMs), hot", ("4", "1.92 TB", "SSD", "RAIDZ1 (VMs), hot", "")),
        ("2 x SSD", ("2", "", "SSD", "", "")),
        ("500GB", ("", "500 GB", "", "", "")),
        ("1 TB, mirrored", ("", "1 TB", "", "mirrored", "")),
        ("1 TB; spare", ("", "1 TB", "", "", "spare")),
        ("NVMe, boot", ("", "", "NVMe", "boot", "")),
        ("Boot, Mirrored; old", ("", "", "", "Boot, Mirrored", "old")),
        ("Bay 1: WD Red; serial 7X", ("", "", "", "", "Bay 1: WD Red; serial 7X")),
        ("Bay 1: WD Red Plus 8 TB, serial 7X", ("", "", "", "", "Bay 1: WD Red Plus 8 TB, serial 7X")),
    ],
)
def test_a_line_as_a_row_and_back(line, row):
    (found,) = drives.parse(line)
    assert tuple(found.values()) == row
    # Written again it may be tidier, and then it stays the same.
    text = drives.compose([found])
    assert drives.parse(text) == [found] and drives.compose(drives.parse(text)) == text


def test_the_form_saves_rows(client, post, admin):
    rows = [
        {"count": "2", "size": "1tb", "type": "NVMe", "use": "Mirrored, Plex; x", "note": "Bought used"},
        {"count": "1", "size": "8 TB", "type": "Shucked, white", "note": "Loud"},
        {"count": "3"},
        {},
    ]
    asset = post("/assets", {"name": "pve1", "kind": "server", "details": {"storage": rows}}).get_json()["id"]
    page = client.get(f"/assets/{asset}?partial=1").get_data(as_text=True)
    assert "2 × 1 TB NVMe, Mirrored, Plex  x; Bought used\n8 TB Shucked  white; Loud" in page
    form = client.get(f"/assets/{asset}/form").get_data(as_text=True)
    assert 'data-rows="details.storage"' in form and 'value="1 TB"' in form


@pytest.mark.parametrize(
    ("row", "says"),
    [
        ({"size": "16"}, "with its unit, such as 1 TB"),
        ({"count": "two", "size": "1 TB"}, "two is not a number"),
    ],
)
def test_what_a_row_refuses(post, admin, row, says):
    refused = post("/assets", {"name": "pve1", "kind": "server", "details": {"storage": [row]}})
    assert refused.status_code == 400 and says in refused.get_json()["error"]


def test_a_use_of_ones_own_is_offered_from_then_on(client, post, admin):
    row = {"size": "1 TB", "use": "VMs, Plex transcodes", "note": "Bought used"}
    post("/assets", {"name": "tank", "kind": "nas", "details": {"drives": [row]}})
    form = client.get("/assets/form?kind=server").get_data(as_text=True)
    uses = form.split('id="choices-drive-use"')[1].split('class="choices-add"')[0]
    assert 'value="Plex transcodes"' in uses and uses.count('value="VMs"') == 1
    assert "Bought used" not in form
