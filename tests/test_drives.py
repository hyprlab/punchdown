"""Drives: rows in the form, text in the record, and back again."""

import pytest

from punchdown import drives


@pytest.mark.parametrize(
    ("line", "row"),
    [
        ("2 × 1 TB NVMe, mirrored", ("2", "1 TB", "NVMe", "mirrored")),
        ("4 x 1.92tb SSD, RAIDZ1 (VMs), hot", ("4", "1.92 TB", "SSD", "RAIDZ1 (VMs), hot")),
        ("2 x SSD", ("2", "", "SSD", "")),
        ("500GB", ("", "500 GB", "", "")),
        ("1 TB, mirrored", ("", "1 TB", "", "mirrored")),
        ("NVMe, boot", ("", "", "NVMe", "boot")),
        ("Bay 1: WD Red Plus 8 TB, serial 7X", ("", "", "", "Bay 1: WD Red Plus 8 TB, serial 7X")),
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
        {"count": "2", "size": "1tb", "type": "NVMe", "note": "Mirrored"},
        {"count": "1", "size": "8 TB", "type": "Shucked, white"},
        {"count": "3"},
        {},
    ]
    asset = post("/assets", {"name": "pve1", "kind": "server", "details": {"storage": rows}}).get_json()["id"]
    page = client.get(f"/assets/{asset}?partial=1").get_data(as_text=True)
    assert "2 × 1 TB NVMe, Mirrored\n8 TB Shucked  white" in page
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
