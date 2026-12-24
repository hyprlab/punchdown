"""Every make and model there is to pick from, and hostnames."""

import pytest

from punchdown import hostname
from punchdown.catalog import KINDS, makes
from punchdown.catalog.popular import TEXTS

from .conftest import add

LISTS = sorted(path.stem for path in makes.LISTS.glob("*.txt"))


def names(kind, field, query, maker=""):
    return [model.whole for model in makes.search(kind, field, query, maker)[0]]


@pytest.mark.parametrize("name", LISTS)
def test_a_list_is_well_formed(name):
    """No model twice under its maker, nothing longer than a field holds, and
    no maker with nothing under it."""
    lines = (makes.LISTS / f"{name}.txt").read_text("utf-8").splitlines()
    models = [model for _text, model in makes._read(name)]
    seen = [(model.maker, model.name) for model in models]
    assert len(seen) == len(set(seen))
    assert all(model.name == model.name.strip() and len(model.whole) <= 120 for model in models)
    makers = [line for line in lines if line.startswith("[")]
    assert all(lines) and len(makers) == len({model.maker.lower() for model in models} - {""}) + (
        "[]" in lines
    )


def test_every_list_is_for_a_field():
    asked = {
        name
        for kind in KINDS.values()
        for field in kind.fields
        for name in makes.lists_for(kind.key, field.key)
    }
    assert asked == set(LISTS)


def test_what_is_popular_is_on_the_lists():
    """So a model picked from the few shown first is spelled as when found."""
    for name, text in TEXTS.items():
        kind, _dot, key = name.rpartition(".")
        if key != "model" and key not in makes.WHOLE:
            continue
        kinds = [kind] if kind else [k.key for k in KINDS.values() if any(f.key == key for f in k.fields)]
        for one in kinds:
            known = {model.name if key == "model" else model.whole for _text, model in makes._every(one, key)}
            assert set(text.split("; ")) - {"Integrated"} <= known, name


def test_finding_a_model():
    assert names("server", "cpu", "i5 8500t")[0] == "Intel Core i5-8500T"
    assert names("pc", "gpu", "rtx 3060")[:2] == ["NVIDIA GeForce RTX 3060", "NVIDIA GeForce RTX 3060 8GB"]
    # A server is often a small PC.
    assert names("server", "model", "m720q")[0] == "Lenovo ThinkCentre M720q"
    # The one meant comes before those it is only a part of.
    assert names("sbc", "model", "pi 5")[0] == "Raspberry Pi Pi 5"
    assert names("switch", "model", "usw-lite-8-poe") == ["Ubiquiti UniFi Switch Lite 8 PoE"]
    assert names("iot", "model", "sonoff temperature")
    assert names("server", "model", "no such thing") == []


def test_only_the_models_of_a_maker_that_has_some():
    assert {model.split()[0] for model in names("server", "model", "", "dell")} == {"Dell"}
    assert names("server", "model", "proliant dl380 gen9", "Dell") == ["HPE ProLiant DL380 Gen9"]
    found, more = makes.search("server", "model", "")
    assert len(found) == makes.MOST and more == makes.count("server", "model") - makes.MOST


@pytest.mark.parametrize(
    ("kind", "since"),
    [
        ("cpu", "Intel Core 2 Duo E6600;AMD Athlon 64 X2 5000+;Intel Core i9-14900K;AMD Ryzen 9 9950X3D"),
        ("cpu", "Intel Xeon E5-2690 v4;AMD EPYC 9654;Intel Pentium G4560;Intel Core Ultra 7 265K"),
        ("gpu", "NVIDIA GeForce 8800 GT;AMD Radeon HD 5870;NVIDIA GeForce RTX 5090;AMD Radeon RX 9070 XT"),
        ("gpu", "Intel Arc B580;NVIDIA GeForce GTX 1080 Ti;NVIDIA RTX A2000;NVIDIA Tesla P40"),
    ],
)
def test_twenty_years_are_there(kind, since):
    for wanted in since.split(";"):
        assert names("server", kind, wanted)[0].startswith(wanted), wanted


def test_what_the_server_answers(client, post, admin):
    found = client.get("/assets/models/server/model?q=r730").get_json()
    assert found["more"] == 0
    assert found["options"][0] == {
        "value": "PowerEdge R730",
        "label": "PowerEdge R730",
        "hint": "Dell",
        "icon": "",
        "maker": "Dell",
    }
    own = client.get("/assets/models/server/model?q=r730&maker=Dell").get_json()
    assert own["options"][0]["hint"] == ""
    makers = client.get("/assets/models/server/maker?q=dell").get_json()
    assert [option["value"] for option in makers["options"]] == ["Dell"]
    assert client.get("/assets/models/server/notes?q=a").get_json() == {"options": [], "more": 0}
    assert client.get("/assets/models/spaceship/model").status_code == 404


def test_the_form_says_who_makes_a_popular_model(client, post, admin):
    html = client.get("/assets/form?kind=server").get_data(as_text=True)
    assert 'value="PowerEdge R730" ' in html and 'data-maker="Dell"' in html
    assert 'data-search="/assets/models/server/cpu"' in html


@pytest.mark.parametrize(
    ("name", "host"),
    [
        ("Zoë's Rack_Server #2 ", "zoes-rack-server-2"),
        ("pve1.home", "pve1-home"),
        ("日本", ""),
        ("x" * 80, "x" * 63),
    ],
)
def test_a_hostname_from_a_name(name, host):
    assert hostname.of(name) == host


def test_a_hostname_is_saved_clean(client, post, admin):
    asset = add(post, "NAS", "nas", details={"hostname": " My NAS!.Home..arpa. "})
    assert "my-nas.home.arpa" in client.get(f"/assets/{asset}").get_data(as_text=True)
    assert 'value="living-room"' in client.get("/assets/form?kind=iot&name=Living+room").get_data(
        as_text=True
    )


def test_one_added_in_the_guide_has_its_hostname(client, post, admin):
    made = post("/guide", {"kind": "camera", "name": "Front Door"}).get_json()
    assert "front-door" in client.get(f"/assets/{made['id']}").get_data(as_text=True)
    assert post("/guide", {"kind": "patch_panel", "name": "Panel A"}).status_code == 200
