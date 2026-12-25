"""Importing a spreadsheet: reading the file, matching its columns, and what
each cell becomes. The records it makes are in test_spreadsheet_records.py."""

import io

import pytest

from punchdown.catalog import KINDS
from punchdown.spreadsheet import reading, values

from .test_spreadsheet_records import LIST


@pytest.fixture()
def columns(send_csv):
    """What each column is taken for, by its name."""

    def guess(text, plan=None, **more):
        found = send_csv(text, plan, url="/import/csv/columns", **more).get_json()
        return {column["name"]: column["target"] for column in found["columns"]}, found

    return guess


# ———— Reading ————


@pytest.mark.parametrize(
    "data",
    [
        b"Name,IP\npve1,10.0.1.5\n",
        b"Name;IP\r\npve1;10.0.1.5\r\n",
        b"Name\tIP\npve1\t10.0.1.5",
        b"Name|IP\npve1|10.0.1.5",
        b"sep=;\r\nName;IP\r\npve1;10.0.1.5",
        "\ufeffName,IP\npve1,10.0.1.5\n".encode(),
        "Name,IP\npve1,10.0.1.5\n".encode("utf-16"),
        b'My servers,\n\nName,IP\n"pve1","=""10.0.1.5"""\n',
        b"Name,IP\n , \npve1\xa0,10.0.1.5,\n",
    ],
)
def test_a_file_however_it_was_written(data):
    sheet = reading.read(io.BytesIO(data))
    assert sheet.names[:2] == ["Name", "IP"]
    assert [cells[:2] for _number, cells in sheet.rows] == [["pve1", "10.0.1.5"]]


def test_a_file_without_names_for_its_columns():
    sheet = reading.read(io.BytesIO(b"pve1,10.0.1.5\npve2,10.0.1.6"))
    assert not sheet.headed and sheet.names == ["Column 1", "Column 2"] and len(sheet.rows) == 2
    assert len(reading.read(io.BytesIO(b"pve1\npve2"), headed=False).rows) == 2


@pytest.mark.parametrize(
    "data, says",
    [
        (b"", "nothing in this file"),
        (b"Name,IP\n", "no rows"),
        (b"PK\x03\x04rest", "Save it as CSV"),
        (b"a\x00b", "isn't a CSV"),
        (b"a," * 300 + b"\nb", "at most 200 columns"),
        (b"Name\n" + b"x\n" * 2001, "at most 2000 rows"),
        (b"Name\n" + b"x" * 1_000_001, "can't be read"),
        (b"x" * (reading.MAX_MB * 1024**2 + 1), "at most 10 MB"),
    ],
)
def test_a_file_that_cannot_be_taken(send_csv, data, says):
    assert says in send_csv(data).get_json()["error"]


def test_no_file(client, csrf, admin):
    resp = client.post("/import/csv", data={"plan": "{nonsense"}, headers={"X-CSRF": csrf})
    assert resp.status_code == 400 and "Choose a CSV file" in resp.get_json()["error"]


# ———— One cell ————

FIELDS = {each.key: each for kind in reversed(KINDS.values()) for each in kind.fields}


@pytest.mark.parametrize(
    "key, text, unit, kept, whole",
    [
        ("ram", "64", "", "64", True),
        ("ram", "64 GB", "", "64", True),
        ("ram", "65536", "mb", "64", True),
        ("ram", "1.5 TiB", "", "1536", True),
        ("ram", "64 GB DDR4", "", "64", False),
        ("ram", "lots", "", "", False),
        ("ports", "24 ports", "", "24", True),
        ("ports", "24 SFP", "", "24", False),
        ("va", "1.5 kVA", "", "1500", True),
        ("capacity", "1,500 GB", "", "1.5", True),
        ("capacity", "1.536,5", "", "1536.5", True),
        ("bought", "2024-03-05 00:00:00", "", "2024-03-05", True),
        ("bought", "3/5/24", "", "2024-03-05", True),
        ("bought", "5 Mar 2024", "", "2024-03-05", True),
        ("bought", "March 5, 2024", "", "2024-03-05", True),
        ("bought", "45356", "", "2024-03-05", True),
        ("bought", "13/13/2024", "", "", False),
        ("bought", "last year", "", "", False),
        ("url", "https://10.0.1.5:8006", "", "https://10.0.1.5:8006", True),
        ("url", "10.0.1.5:8006", "", "https://10.0.1.5:8006", True),
        ("url", "nas.lan/admin", "", "http://nas.lan/admin", True),
        ("url", "ask Sam", "", "", False),
        ("status", "Decommissioned", "", "Retired", True),
        ("status", "in use", "", "In use", True),
        ("storage", "2x 1TB NVMe, 4 TB HDD", "", "2 × 1 TB NVMe\n4 TB HDD", True),
        ("os", "x" * 600, "", "", False),
    ],
)
def test_a_cell_as_its_field_takes_it(key, text, unit, kept, whole):
    assert values.fit(FIELDS[key], text, unit) == (kept, whole)


def test_which_of_day_and_month_is_first():
    assert values.date_order(["3/4/2024", "13/4/2024"]) == "dmy"
    assert values.date_order(["3/4/2024", "4/13/2024"]) == "mdy"
    assert values.date_order(["3/4/2024"]) == "" and values.date_order(["2024-03-04"]) is None


@pytest.mark.parametrize(
    "word, key",
    [
        ("VM", "vm"),
        ("Access Points", "access_point"),
        ("PoE switch", "switch"),
        ("raspberry-pi", "sbc"),
        ("", None),
        ("?", None),
        ("zebra", None),
    ],
)
def test_the_kind_a_word_means(word, key):
    found = values.kind_of(word)
    assert (found.key if found else None) == key


# ———— Matching ————


def test_the_columns_are_matched_by_their_names(columns):
    guessed, found = columns(LIST)
    assert guessed == {
        "Device Name": "name",
        "Type": "kind",
        "Manufacturer": "f:maker",
        "Model": "f:model",
        "IP Address": "ip",
        "MAC": "mac",
        "Memory (MB)": "f:ram",
        "Purchase Date": "f:bought",
        "Status": "f:status",
        "Location": "extra",
        "Runs on": "host",
        "Username": "username",
        "Password": "password",
        "Notes": "notes",
        "Storage": "f:storage",
        "Groups": "tags",
    }
    assert found["rows"] == 3 and found["headed"] and not found["dates"]


def test_a_password_is_not_sent_back(send_csv):
    text = "Name,Root password,Wi-Fi PASS,Kept\npve1,hunter2,letmein,x\n"
    resp = send_csv(text, {"columns": ["name", "extra", "", ""]}, url="/import/csv/columns")
    assert b"hunter2" not in resp.data and b"letmein" not in resp.data
    assert b"hunter2" not in send_csv(text, {"kind": "server"}).data


def test_the_columns_are_matched_by_what_is_in_them(columns):
    guessed, found = columns("pve1,10.0.1.5,aa:bb:cc:dd:ee:01\npve2,10.0.1.6 10.0.2.6,aabb.ccdd.ee02\n")
    assert list(guessed.values()) == ["extra", "ip", "mac"] and not found["headed"]


def test_a_type_that_is_no_kind_is_not_taken_for_one(columns):
    assert columns("Name,Type\npve1,PowerEdge R730\n", {"kind": "server"})[0]["Type"] == "f:model"


def test_a_hostname_is_a_name_when_there_is_no_other(columns):
    assert columns("Hostname,OS\npve1,Debian\n", {"kind": "server"})[0]["Hostname"] == "name"
    both = columns("Name,Hostname,Model,Product\nA,pve1,R730,R730\n", {"kind": "server"})[0]
    assert both == {"Name": "name", "Hostname": "f:hostname", "Model": "f:model", "Product": "extra"}


@pytest.mark.parametrize(
    "file, kind",
    [
        ("Servers.csv", "server"),
        ("my-switches.csv", "switch"),
        ("docs.csv", "document"),
        ("list.csv", ""),
        ("csv", ""),
    ],
)
def test_the_name_of_the_file_says_what_the_rows_are(columns, file, kind):
    assert columns("Name\nabc\n", name=file)[1]["kind"] == kind


def test_a_column_of_kinds_before_the_name_of_the_file(columns):
    text = "Type;ID;Node;Name;CPUs;Memory;Disk size\nqemu;100;pve1;plex;4;8.00 GiB;64.00 GiB\n"
    guessed, found = columns(text, name="proxmox.csv")
    assert list(guessed.values()) == ["kind", "f:vmid", "host", "name", "f:cores", "f:ram", "f:disk"]
    assert found["kind"] == ""


def test_what_was_chosen_stays(columns):
    plan = {"kind": "server", "columns": ["", "skip", "f:nonsense"]}
    guessed, found = columns("Name,CPU,OS\npve1,Xeon,\n", plan)
    assert guessed == {"Name": "name", "CPU": "skip", "OS": "f:os"} and found["columns"][2]["empty"]


@pytest.mark.parametrize(
    "plan, says",
    [
        ({"kind": "server", "columns": ["skip", "skip"]}, "which column has the name"),
        ({}, "what each row is"),
        ([], "what each row is"),
        ({"kind": 3, "columns": 4, "answers": [], "same": "no"}, "what each row is"),
    ],
)
def test_a_plan_that_says_too_little(send_csv, plan, says):
    assert says in send_csv("Name,CPU\npve1,Xeon\n", plan).get_json()["error"]
