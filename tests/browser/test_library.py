"""The lists: views, sorting, filters, the sidebar's counts and pins, tags,
and the trash."""

import re

from playwright.sync_api import expect

from .conftest import card, open_record, open_settings, pointer_offset, wait_for_reload


def test_the_first_screen_of_an_empty_library(page):
    page.goto("/")
    expect(page.locator(".empty-title")).to_have_text("Document your stuff!")
    page.get_by_role("button", name="Write a document").click()
    expect(page.locator('#panel [data-form="document"]')).to_be_visible()
    page.goto("/")
    page.get_by_role("button", name="Add what you have").click()
    expect(page.locator('#panel [data-form="kinds"]')).to_be_visible()
    expect(page).to_have_url(re.compile(r"/$"))
    page.keyboard.press("Escape")
    page.get_by_role("button", name="Start the setup guide").click()
    expect(page.locator("#guide-title")).to_have_text("How Punchdown works")


def test_cards_and_list_views(page, api):
    api.doc("First", "The body of the first")
    page.reload()
    expect(page.locator(".grid--list .row")).to_have_count(1)
    page.locator('.viewswitch-btn[title="Cards"]').click()
    expect(page).to_have_url(re.compile(r"view=cards"))
    expect(page.locator(".grid--cards .card")).to_have_count(1)
    expect(page.locator(".card-dek")).to_have_text("The body of the first")
    expect(page.locator(".viewswitch-btn.is-active")).to_have_attribute("title", "Cards")
    page.locator('.viewswitch-btn[title="List"]').click()
    expect(page.locator(".grid--list .row")).to_have_count(1)


def test_long_names_stay_in_their_column(page, api):
    about = [api.asset(f"AirPort Extreme Base Station with a long name, number {n}") for n in range(4)]
    api.doc("Wi-Fi: which access point goes where", assets=about, tags=["network/wifi", "radio"])
    page.reload()
    cut = "e => e.scrollWidth > e.clientWidth"
    assert not page.locator(".row-title a").evaluate(cut)
    assert page.locator(".row-about .subject span").first.evaluate(cut)
    expect(page.locator(".row-about .tag--more")).to_have_text("+3")
    page.goto("/docs?view=cards")
    kicker = page.locator(".kicker")
    assert not kicker.evaluate(cut)
    boxes = [one.bounding_box() for one in kicker.locator(".subject").all()]
    assert all(a["x"] + a["width"] <= b["x"] for a, b in zip(boxes, boxes[1:], strict=False))


def test_what_does_not_fit_a_column_is_in_a_popover(page, api):
    about = [api.asset(f"Server {n}") for n in range(9)]
    api.doc("Everything", assets=about, tags=[f"a-longer-tag-{n}" for n in range(6)])
    api.doc("One thing", assets=about[:1], tags=["backup"])
    page.reload()
    rows = page.locator(".row--document")
    many, one = rows.filter(has_text="Everything"), rows.filter(has_text="One thing")
    for column in (".row-about", ".row-tags"):
        lefts = {row.locator(f"{column} a").first.bounding_box()["x"] for row in (many, one)}
        assert len(lefts) == 1
        expect(one.locator(f"{column} .tag--more")).to_be_hidden()
    more = many.locator(".row-about .tag--more")
    before = many.locator(".row-about .subject:visible").count()
    expect(more).to_have_text(f"+{9 - before}")
    more.click()
    pop = page.locator("#more-pop")
    expect(pop.locator(".popover-title")).to_have_text("Connected to")
    expect(pop.locator(".subject:visible")).to_have_count(9)
    # Straight on to another one, with this one open.
    many.locator(".row-tags .tag--more").click()
    expect(pop.locator(".popover-title")).to_have_text("Tags")
    expect(pop.locator(".tag:visible")).to_have_count(6)
    page.keyboard.press("Escape")
    page.set_viewport_size({"width": 1900, "height": 800})
    expect(more).not_to_have_text(f"+{9 - before}")
    assert many.locator(".row-about .subject:visible").count() > before
    more.click()
    pop.get_by_text("Server 8").click()
    expect(page.locator(".page-title")).to_contain_text("Server 8")


def test_the_default_view_is_a_preference(page, api):
    api.doc("First")
    open_settings(page)
    page.locator(".seg").get_by_text("Cards").click()
    expect(page.locator("#toast")).to_have_text("Default view saved")
    page.goto("/docs")
    expect(page.locator(".grid--cards .card")).to_have_count(1)


def test_the_sort_menu(page, api):
    for title in ("banana", "Apple", "cherry"):
        api.doc(title)
    page.reload()
    titles = page.locator(".row-title")
    expect(titles).to_have_text(["cherry", "Apple", "banana"])
    menu = page.locator("#sort-menu")
    menu.locator(".menubtn").click()
    expect(menu.locator(".menupop")).to_be_visible()
    expect(menu.locator(".menubtn")).to_have_attribute("aria-expanded", "true")
    assert pointer_offset(menu) == 0
    page.keyboard.press("Escape")
    expect(menu.locator(".menupop")).to_be_hidden()
    menu.locator(".menubtn").click()
    menu.get_by_role("menuitem", name="Title").click()
    expect(page).to_have_url(re.compile(r"sort=title"))
    expect(titles).to_have_text(["Apple", "banana", "cherry"])
    expect(menu.locator(".menubtn-label")).to_have_text("Title, A to Z")


def test_filters_lead_to_what_is_missing(page, api):
    server = api.asset("pve1")
    api.doc("Attached", assets=[server], tags=["proxmox"])
    api.doc("Loose")
    page.reload()
    filters = page.get_by_role("navigation", name="Filter")
    expect(filters.locator(".filter")).to_have_text(["All 2", "Not attached 1", "Untagged 1"])
    filters.get_by_text("Not attached").click()
    expect(page).to_have_url(re.compile("filter=loose"))
    expect(page.locator(".row-title")).to_have_text(["Loose"])
    expect(filters.locator(".is-active")).to_contain_text("Not attached")


def test_the_sidebar_counts_and_leads(page, api):
    api.asset("pve1")
    api.asset("Jellyfin", "service")
    api.doc("Notes", tags=["media"])
    page.reload()
    nav = page.get_by_role("navigation", name="Library")
    expect(nav.locator(".navitem")).to_have_text(
        [
            re.compile("Dashboard"),
            re.compile(r"Documents\s*1"),
            re.compile(r"Hardware\s*1"),
            re.compile(r"Software\s*1"),
            re.compile("Tags"),
        ]
    )
    nav.get_by_role("link", name=re.compile("Hardware")).click()
    expect(page.locator(".context-title")).to_have_text("Hardware")
    expect(page).to_have_title("Hardware · Punchdown")
    expect(page.locator(".row-title")).to_have_text(["pve1"])
    expect(nav.locator(".navitem.is-active")).to_contain_text("Hardware")
    nav.get_by_role("link", name=re.compile("Software")).click()
    expect(page.locator(".row-title")).to_have_text(["Jellyfin"])
    page.locator("#sidebar-section-tags").get_by_text("media").click()
    expect(page.locator("h1.page-title")).to_have_text("#media")


def test_hardware_by_kind(page, api):
    api.asset("pve1")
    api.asset("core", "switch")
    page.goto("/hardware")
    page.get_by_role("navigation", name="Kind").get_by_text("Switches").click()
    expect(page.locator(".row-title")).to_have_text(["core"])
    page.wait_for_load_state()
    page.get_by_role("button", name="Add switch").click()
    expect(page.locator("#panel .sidepanel-title")).to_have_text("New switch")


def test_pinning_puts_it_in_the_sidebar(page, api):
    api.doc("Pin me")
    page.reload()
    open_record(page, "Pin me")
    pin = page.locator("[data-pin]")
    expect(pin).to_have_attribute("aria-pressed", "false")
    wait_for_reload(page, lambda: page.keyboard.press("p"))
    expect(pin).to_have_attribute("aria-pressed", "true")
    pinned = page.locator("#sidebar-section-pinned")
    expect(pinned.locator(".sideitem")).to_have_text(["Pin me"])
    expect(pinned.locator(".is-active")).to_have_count(1)
    wait_for_reload(page, lambda: pin.click())
    expect(pinned).to_have_count(0)


def test_deleting_and_undoing(page, api, server):
    api.doc("Keep me")
    doomed = api.doc("Doomed", "Its body")
    page.reload()
    open_record(page, "Doomed")
    page.get_by_role("button", name="Delete").click()
    expect(page).to_have_url(server.url + "/docs")
    expect(card(page, "Doomed")).to_have_count(0)
    toast = page.locator("#toast")
    expect(toast).to_contain_text("Doomed is in the trash")
    toast.get_by_role("button", name="Undo").click()
    expect(page).to_have_url(f"{server.url}/docs/{doomed}")
    expect(page.locator("#prose")).to_have_text("Its body")


def test_the_trash(page, api):
    first, second = api.doc("First"), api.asset("Second")
    api.post(f"/records/document/{first}/delete")
    api.post(f"/records/asset/{second}/delete")
    third = api.doc("Third")
    api.post(f"/records/document/{third}/delete")
    page.goto("/")
    page.get_by_role("link", name=re.compile("Trash")).click()
    rows = page.locator(".row--trash")
    expect(rows).to_have_count(3)
    page.wait_for_load_state()
    rows.filter(has_text="First").get_by_role("button", name="Restore").click()
    expect(page.locator("h1.page-title")).to_have_text("First")
    page.goto("/trash")
    rows.filter(has_text="Second").get_by_role("button", name="Delete for good").click()
    ask = page.locator("#ask-modal")
    expect(ask.locator("#ask-title")).to_have_text("Delete Second for good?")
    wait_for_reload(page, lambda: ask.get_by_role("button", name="Delete").click())
    expect(rows).to_have_count(1)
    page.locator("#trash-empty").click()
    wait_for_reload(page, lambda: ask.get_by_role("button", name="Empty the trash").click())
    expect(page.locator("#toast")).to_have_text("The trash is empty")
    expect(page.locator(".empty-title")).to_have_text("The trash is empty")


def test_a_tag_s_page(page, api):
    api.asset("core", "switch", tags=["network/vlan"])
    api.doc("Trunks", "About #network/vlan and #cisco", tags=[])
    page.goto("/tags")
    group = page.locator(".taggroup", has_text="network")
    group.get_by_role("link", name=re.compile("vlan")).click()
    expect(page.locator(".block-title")).to_have_text(
        [re.compile("Hardware and software"), re.compile("Documents")]
    )
    page.get_by_title("Also tagged cisco").click()
    expect(page.locator(".row-title")).to_have_text(["Trunks"])


def test_renaming_a_tag_changes_it_everywhere(page, api, server):
    doc = api.doc("Trunks", "About #vlan here")
    page.goto("/tags/vlan")
    page.get_by_role("button", name="Rename the tag").click()
    field = page.get_by_label("New name")
    expect(field).to_be_focused()
    field.fill("network/vlan")
    page.keyboard.press("Enter")
    expect(page).to_have_url(f"{server.url}/tags/network/vlan")
    page.goto(f"/docs/{doc}")
    expect(page.locator("#prose .hashtag")).to_have_text("#network/vlan")


def test_removing_a_tag(page, api, server):
    api.doc("Trunks", tags=["vlan"])
    page.goto("/tags/vlan")
    page.get_by_role("button", name="Remove the tag").click()
    page.locator("#ask-modal").get_by_role("button", name="Remove the tag").click()
    expect(page).to_have_url(server.url + "/tags")
    expect(page.locator(".empty-title")).to_have_text("No tags yet")


def test_an_account_that_reads_has_nothing_to_edit_with(new_page, api, server):
    asset = api.asset("pve1", credentials=[{"username": "root", "password": "hunter2"}])
    doc = api.doc("Notes", "- [ ] Do it")
    page = new_page(api.reader(server))
    page.goto(f"/docs/{doc}")
    expect(page.locator("#prose [data-task]")).to_be_disabled()
    expect(page.locator(".topbar-actions button")).to_have_count(0)
    page.keyboard.press("n")
    page.keyboard.press("e")
    page.goto(f"/assets/{asset}")
    expect(page.locator(".login")).to_have_count(0)
    expect(page.locator("#panel")).to_have_attribute("inert", "")
    expect(page.locator(".topbar-add")).to_have_count(0)
