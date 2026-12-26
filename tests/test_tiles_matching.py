"""Which record a service of Tiles is taken for, and what kind a new one is."""

import pytest

from punchdown.tiles import icon_names, kinds, marks, matching

from .conftest import add
from .tiles import container, service


@pytest.fixture()
def suggest(app, post, admin):
    """The names of what each service is matched with, and whether it is sure."""

    def run(*services):
        with app.app_context():
            free = matching.free()
            names = {asset.id: asset.name for asset in free}
            found = matching.suggest(matching.scores(list(services), free))
            return {ident: (names[match.asset_id], match.sure) for ident, match in found.items()}

    return run


def lan(ip="", mac=""):
    return [{"name": "LAN", "ip": ip, "mac": mac}]


def test_the_same_mac_settles_it_whatever_the_name(post, suggest):
    add(post, "Garage switch", "switch", interfaces=lan("10.0.0.2", "aa:bb:cc:dd:ee:ff"))
    add(post, "Netgear", "switch", interfaces=lan("10.0.0.3"))
    device = {"source": "device", "name": "GS308", "ip": "10.0.0.9"}
    found = suggest(service("s", "Netgear GS308", ip="10.0.0.9", mac="AA:BB:CC:DD:EE:FF", found=device))
    assert found == {"s": ("Garage switch", True)}


def test_one_app_on_two_servers_is_matched_on_the_right_one(post, suggest):
    for name, ip in (("alpha", "10.0.0.1"), ("beta", "10.0.0.2")):
        host = add(post, name, "server", interfaces=lan(ip))
        add(post, f"Netdata ({name})", "service", host_id=host, details={"url": f"http://{ip}:19999"})
    found = suggest(
        container("b", "Netdata", "10.0.0.2", 19999), container("a", "Netdata", "10.0.0.1", 19999)
    )
    assert found == {"a": ("Netdata (alpha)", True), "b": ("Netdata (beta)", True)}


def test_an_app_behind_a_proxy_goes_by_its_server_and_name(post, suggest):
    host = add(post, "docker-vm", "vm", interfaces=lan("10.0.0.5"))
    details = {"port": "8096/tcp"}
    add(
        post,
        "Jellyfin",
        "service",
        host_id=host,
        details=details,
        extras=[{"label": "Container", "value": "jellyfin"}],
    )
    found = suggest(
        container("j", "Films", "10.0.0.5", 8096, url="https://films.example.com", container="jellyfin")
    )
    assert found == {"j": ("Jellyfin", False)}  # called something else there, so worth a look


def test_a_shared_address_alone_is_no_match(post, suggest):
    add(post, "docker-vm", "vm", interfaces=lan("10.0.0.5"))
    apps = [
        service(name, name, f"http://10.0.0.5:{port}", "10.0.0.5")
        for port, name in enumerate(("One", "Two"), 81)
    ]
    assert suggest(*apps) == {}


def test_what_is_no_match_is_still_offered_first(app, post, admin):
    add(post, "Grafana", "service")
    ident = add(post, "wiki-js", "service")
    with app.app_context():
        scored = matching.scores([service("w", "Wiki")], matching.free())
        assert matching.suggest(scored) == {}
        assert matching.alike(scored["w"]) == [{"id": ident, "why": "Similar name"}]


def test_the_only_two_of_a_name_are_worth_a_look(post, suggest):
    host = add(post, "old", "server", interfaces=lan("10.0.0.1"))
    add(post, "Karakeep", "service", host_id=host)
    assert suggest(container("k", "Karakeep", "10.0.0.2", 3000)) == {"k": ("Karakeep", False)}


def test_another_mac_or_container_says_they_are_two(post, suggest):
    """What each is called is the same: what each is, is not."""
    add(post, "Printer", "printer", interfaces=lan(mac="aa:bb:cc:dd:ee:01"))
    add(post, "Redis", "service", extras=[{"label": "Container", "value": "paperless-redis"}])
    services = (
        service("p", "Printer", mac="aa:bb:cc:dd:ee:02"),
        container("r", "Redis", "10.0.0.5", 6379, container="immich-redis"),
    )
    assert not any(sure for _name, sure in suggest(*services).values())


def test_two_that_fit_alike_are_not_sure(post, suggest):
    add(post, "Pi-hole", "service", details={"url": "http://pihole.lan"})
    add(post, "Pi-hole", "service", details={"url": "http://pihole.lan"})
    assert suggest(service("p", "Pi-hole", "http://pihole.lan")) == {"p": ("Pi-hole", False)}


def test_similar_names_and_hostnames_are_found(post, suggest):
    add(post, "TrueNAS Scale", "nas", details={"hostname": "truenas"})
    add(post, "WP Church Portal (portal.example.org)", "service")
    found = suggest(
        service("t", "TrueNAS", "https://truenas.lan"),
        service("x", "Something else", "https://else.example.org"),
    )
    assert found == {"t": ("TrueNAS Scale", True)}


def test_hardware_and_an_app_of_one_name_are_told_apart(post, suggest):
    add(post, "Frigate", "server", interfaces=lan("10.0.0.7"))
    found = suggest(container("f", "Frigate", "10.0.0.8", 5000))
    assert found.get("f", ("", False))[1] is False


@pytest.mark.parametrize(
    "name, bare, where",
    [("Plex on TrueNAS", "plex", "truenas"), ("dev @ Mercury", "dev", "mercury"), ("Tiles (dev)", "tiles", "dev"),
     ("Home Assistant", "home-assistant", ""), ("(old)", "old", "")],
)  # fmt: skip
def test_a_name_without_where_it_is(name, bare, where):
    assert marks._split(name) == (bare, where)


def test_an_address_that_isnt_one_is_no_mark():
    assert marks._page("http://[bad") == ()


@pytest.mark.parametrize(
    "made, kind",
    [
        (container("a", "Router Stats", "10.0.0.5", 80), "service"),
        (service("a", "Office printer", found={"source": "device"}), "printer"),
        (service("a", "Something", found={"source": "device", "category": "servers"}), "server"),
        (service("a", "Something", found={"source": "device"}), "other_hardware"),
        (service("a", "pfSense", "https://10.0.0.1", "10.0.0.1"), "firewall"),
        (service("a", "NAS photos", "https://photos.example.com"), "service"),
        (service("a", "dev @ Mercury"), "vm"),
        (service("a", "Wiki", "http://10.0.0.5:3000", "10.0.0.5"), "service"),
    ],
)
def test_the_kind_of_a_new_one(made, kind):
    assert kinds.guess(made) == kind


@pytest.mark.parametrize(
    "tiles, here, back",
    [
        ("plex.svg", "plex.svg", "plex.svg"),
        ("plex.png", "plex.svg", "plex.svg"),
        ("sh-plex", "plex.svg", "plex.svg"),
        ("mdi-server-network-#4488CC", "mdi:server-network#4488cc", "mdi-server-network-#4488cc"),
        ("si-github", "simple-icons:github", "si-github"),
        ("", "", ""),
        ("/icons/mine.png", None, None),
        ("https://a.b/c.png", None, None),
    ],
)
def test_icon_names_go_both_ways(tiles, here, back):
    assert icon_names.from_tiles(tiles) == here
    if here is not None:
        assert icon_names.to_tiles(here) == back


def test_an_uploaded_icon_has_no_name_in_tiles():
    assert icon_names.to_tiles("upload:1234") is None
