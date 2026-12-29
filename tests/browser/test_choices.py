"""The dropdowns of things to tick in the forms, and the rows made of them."""

from playwright.sync_api import expect

from .conftest import choose, open_panel, type_own, wait_for_reload


def test_ticking_what_an_address_and_a_sign_in_are_for(page, api):
    asset = api.asset("pve1", interfaces=[{"name": "eno1", "ip": "10.0.20.5"}, {"ip": "10.0.20.6"}])
    page.goto(f"/assets/{asset}")
    form = open_panel(page, "e", "asset")
    nets = form.locator('[data-rows="interfaces"]').locator(".choice button")
    pop = page.locator("#choices-interface")
    choose(page, nets.nth(0), "Ethernet", "LAN")
    # What was there before is kept, as the person's own.
    expect(pop.get_by_role("checkbox", name="eno1")).to_be_checked()
    expect(nets.nth(0)).to_have_text("Ethernet, LAN, eno1")
    # Another row's button moves it there, with that row's own ticks.
    choose(page, nets.nth(1), "Management")
    expect(pop.get_by_role("checkbox", name="Ethernet")).not_to_be_checked()
    expect(pop.get_by_role("checkbox", name="eno1")).to_have_count(0)
    page.keyboard.press("Escape")
    expect(pop).to_be_hidden()
    expect(form).to_be_visible()
    expect(nets).to_have_text(["Ethernet, LAN, eno1", "Management"])
    type_own(page, form.get_by_role("button", name="Username"), "root")
    login = form.locator(".rowset--login").get_by_role("button", name="Used for")
    choose(page, login, "Web", "SSH")
    own = page.locator("#choices-sign-in").get_by_label("Find or add")
    own.fill("proxmox")
    page.locator("#choices-sign-in").get_by_role("button", name="Add").click()
    own.fill("api")  # on the list already, and clicked away from
    form.locator(".sidepanel-title").click()
    expect(login).to_have_text("Web, SSH, API, proxmox")
    wait_for_reload(page, lambda: page.keyboard.press("Control+s"))
    expect(page.locator(".address-name")).to_have_text(
        ["Ethernet, LAN, eno1", "Management", "Web, SSH, API, proxmox"]
    )


def test_unticking_and_a_draft(page, api):
    asset = api.asset("pve1", interfaces=[{"name": "ethernet, LAN", "ip": "10.0.20.5"}])
    page.goto(f"/assets/{asset}")
    button = open_panel(page, "e", "asset").locator('[data-rows="interfaces"] .choice button')
    button.click()
    page.locator("#choices-interface").get_by_role("checkbox", name="LAN").uncheck()
    expect(button).to_have_text("Ethernet")
    page.reload()  # it comes back from the draft
    expect(button).to_have_text("Ethernet")
    button.click()
    page.locator("#choices-interface").get_by_role("checkbox", name="Ethernet").uncheck()
    expect(button).to_have_text("Interface")


def test_what_it_is_for_from_the_list_or_typed(page, api):
    asset = api.asset("pve1", details={"purpose": "VM Hypervisor"})
    page.goto(f"/assets/{asset}")
    form = open_panel(page, "e", "asset")
    button = form.get_by_role("button", name="What it is for")
    expect(button).to_have_text("VM Hypervisor")
    choose(page, button, "Containers")
    own = page.locator("#choices-purpose").get_by_label("Find or add")
    own.fill("Plex transcodes")
    own.press("Enter")
    page.keyboard.press("Escape")
    expect(button).to_have_text("Containers, VM Hypervisor, Plex transcodes")
    wait_for_reload(page, lambda: page.keyboard.press("Control+s"))
    expect(page.locator(".page-lede")).to_have_text("Containers, VM Hypervisor, Plex transcodes")


def test_storage_is_a_row_for_each_drive(page, api):
    asset = api.asset("pve1", details={"storage": "2 x 480 GB SSD, boot"})
    page.goto(f"/assets/{asset}")
    form = open_panel(page, "e", "asset")
    drives = form.locator('[data-rows="details.storage"]')
    expect(drives.get_by_label("Quantity")).to_have_value("2")
    sizes = drives.get_by_role("button", name="Size")
    expect(sizes).to_have_text("480 GB")
    use, note = drives.get_by_role("button", name="Used for"), drives.get_by_label("Notes")
    expect(use).to_have_text("boot")
    choose(page, use, "Mirrored")
    page.keyboard.press("Escape")
    note.fill("Bought used")
    drives.get_by_role("button", name="Add a drive").click()
    page.keyboard.type("4")
    choose(page, sizes.nth(1), "8 TB")
    kind = drives.get_by_role("button", name="Type").nth(1)
    choose(page, kind, "SAS HDD")
    # One type to a drive: choosing it closes the list, and another takes its place.
    expect(page.locator("#choices-drive")).to_be_hidden()
    kind.click()
    page.locator("#choices-drive").get_by_role("checkbox", name="NVMe").check()
    expect(kind).to_have_text("NVMe")
    page.reload()  # the rows come back from the draft
    expect(sizes.nth(1)).to_have_text("8 TB")
    expect(kind).to_have_text("NVMe")
    expect(note.first).to_have_value("Bought used")
    wait_for_reload(page, lambda: page.keyboard.press("Control+s"))
    expect(page.locator(".fact", has_text="Storage").locator("dd")).to_have_text(
        "2 × 480 GB SSD, Boot, Mirrored; Bought used 4 × 8 TB NVMe"
    )


def test_every_tag_is_there_to_tick(page, api):
    api.asset("tank", "nas", tags=["storage", "storage/zfs", "rack"])
    asset = api.asset("pve1", tags=["rack"])
    page.goto(f"/assets/{asset}")
    form = open_panel(page, "e", "asset")
    chips = form.locator('[data-chips="tags"] .chipin')
    pop = page.locator("#choices-tags")
    form.get_by_label("Tags", exact=True).click()
    expect(pop.locator(".menuopt:visible")).to_have_text(["rack", "storage", "storage/zfs"])
    expect(pop.get_by_role("checkbox", name="rack")).to_be_checked()
    expect(pop.get_by_label("Find or add")).to_be_focused()
    page.keyboard.type("zfs")
    expect(pop.locator(".menuopt:visible")).to_have_text(["storage/zfs"])
    pop.get_by_role("checkbox", name="storage/zfs").check()
    page.keyboard.press("Escape")
    form.locator('[popovertarget="choices-tags"]').click()
    pop.get_by_role("checkbox", name="rack").uncheck()
    pop.get_by_label("Find or add").fill("#Quorum device")
    page.keyboard.press("Enter")
    expect(chips).to_have_text(["storage/zfs", "quorum-device"])
    page.keyboard.press("Escape")
    chips.first.get_by_role("button").click()
    wait_for_reload(page, lambda: page.keyboard.press("Control+s"))
    expect(page.locator(".page-meta .tag")).to_have_text(["quorum-device"])


def test_what_a_document_is_about_is_ticked(page, api):
    for name, kind in (("pve1", "server"), ("Jellyfin", "service")):
        api.asset(name, kind)
    form = open_panel(page, "n", "document")
    form.get_by_label("Connected to", exact=True).click()
    pop = page.locator("#choices-assets")
    expect(pop.locator(".menupop-head:visible")).to_have_text(["Hardware", "Software"])
    expect(pop.get_by_label("Find", exact=True)).to_be_focused()
    page.keyboard.type("jelly")
    page.keyboard.press("Enter")  # only what is in the library, so the one found
    expect(form.locator('[data-chips="assets"] .chipin')).to_have_text("Jellyfin")
    page.reload()
    expect(form.locator('[data-chips="assets"] .chipin')).to_have_text("Jellyfin")


def test_what_follows_from_the_name_and_the_address(page, api):
    api.asset("tank", "nas", details={"hostname": "tank.example.net"})
    asset = api.asset("Pve 1", details={"hostname": "pve-1"}, interfaces=[{"ip": "10.0.1.5/24"}])
    page.goto(f"/assets/{asset}")
    form = open_panel(page, "e", "asset")
    url = form.get_by_role("button", name="Admin page")
    choose(page, url, "https://10.0.1.5:8006")
    type_own(page, form.get_by_role("button", name="Username"), "jo")
    choose(page, form.get_by_role("button", name="SSH"), "jo@10.0.1.5")
    # What another field says since is offered too.
    form.get_by_label("Hostname").fill("pve2")
    url.click()
    offered = page.locator("#choices-url")
    expect(offered.get_by_role("checkbox", name="https://pve2.example.net")).to_be_visible()
    expect(offered.get_by_role("checkbox", name="https://10.0.1.5:8006")).to_be_checked()


def test_a_network_from_its_vlan(page, api):
    asset = api.asset("Servers", "network", details={"vlan": "20"})
    page.goto(f"/assets/{asset}")
    form = open_panel(page, "e", "asset")
    for name, value in (
        ("Subnet", "10.0.20.0/24"),
        ("Gateway", "10.0.20.1"),
        ("DHCP range", "10.0.20.100 to 10.0.20.199"),
    ):
        button = form.get_by_role("button", name=name)
        button.click()
        page.locator(".choices:popover-open").get_by_role("checkbox", name=value, exact=True).check()
        expect(button).to_have_text(value)


def test_a_port_map_counts_on(page, api):
    api.asset("pve1")
    asset = api.asset("sw-core", "switch", details={"portmap": "7: router, upstairs"})
    page.goto(f"/assets/{asset}")
    form = open_panel(page, "e", "asset")
    ports = form.locator('[data-rows="details.portmap"]')
    there = ports.get_by_role("button", name="What is there")
    expect(there).to_have_text("router, upstairs")
    ports.get_by_role("button", name="Add a row").click()
    expect(ports.get_by_label("Number")).to_have_count(2)
    expect(ports.get_by_label("Number").nth(1)).to_have_value("8")
    choose(page, there.nth(1), "pve1")
    ports.get_by_role("button", name="Add a row").click()  # left empty, so not kept
    wait_for_reload(page, lambda: page.keyboard.press("Control+s"))
    expect(page.locator(".fact", has_text="Port map").locator("dd")).to_have_text(
        "7: router, upstairs 8: pve1"
    )
