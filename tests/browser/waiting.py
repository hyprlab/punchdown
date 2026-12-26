"""What the pictures wait for: an instance connected to a stand-in for Tiles, and a form from a starter."""

import pytest
from playwright.sync_api import expect

from ..tiles import FakeTiles, Served, container, service
from .conftest import Api, Server, open_panel


@pytest.fixture(scope="module")
def tiles_server(tmp_path_factory):
    """An instance that is connected to Tiles, with something waiting."""
    fake = FakeTiles(
        container("p", "Plex", "10.0.0.5", 32400, description="Films"),
        container("s", "Sonarr", "10.0.0.5", 8989, description="Series"),
        service("k", "Karakeep", "https://keep.example.com", group="Reading"),
        service("n", "NAS", "http://10.0.0.9", "10.0.0.9"),
    )
    with Server(tmp_path_factory.mktemp("tiles")) as server, Served(fake) as served:
        admin = Api(server).setup()
        plex = admin.asset("Plex", "service", details={"url": "http://10.0.0.5:32400"})
        nas = admin.asset("Vault", "nas", interfaces=[{"ip": "10.0.0.9"}])
        admin.asset("Karakeep", "service")
        admin.post("/admin/tiles/connect", {"link": served.link})
        ways = {"tiles": "ask", "here": "ask"}
        admin.post(
            "/admin/tiles/bring", {"plan": {"matches": {"p": plex, "n": nas}}, "ways": ways, "save": True}
        )
        fake.set("p", url="http://10.0.0.5:32401", description="Films and series")
        admin.post(f"/assets/{plex}", {"name": "Plex", "details": {"purpose": "Movies"}})
        del fake.services["n"]
        admin.post("/admin/tiles/sync")
        yield server, {"admin": admin}


def start_from(page, name="How-to"):
    """A new document from a starter, with its preview drawn."""
    open_panel(page, "n", "document").locator("#starters").get_by_role("button", name=name).click()
    expect(page.locator(".prose h2").last).to_be_attached()
