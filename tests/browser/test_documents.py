"""Writing and reading documents: the form beside its preview, starters, what
a document is about, and a page's tasks, headings and code."""

import re

from playwright.sync_api import expect

from .conftest import PHONE, open_panel, open_record, wait_for_reload


def test_writing_one(page, api, server):
    api.asset("pve1")
    form = open_panel(page, "n", "document")
    title = form.get_by_label("Title")
    expect(title).to_be_focused()
    title.fill("Replace a disk")
    about = form.get_by_label("Connected to", exact=True)
    about.fill("pve")
    expect(page.locator(".suggest .pick")).to_have_text([re.compile("pve1")])
    page.keyboard.press("Enter")
    expect(form.locator('[data-chips="assets"] .chipin')).to_have_text("pve1")
    tags = form.get_by_label("Tags", exact=True)
    tags.fill("zfs,")
    tags.type("Hot swap,")
    expect(form.locator('[data-chips="tags"] .chipin')).to_have_text(["zfs", "hot-swap"])
    form.locator("textarea").fill("Run `zpool status`.\n\n## Swap it")
    # The page beside it shows it as it will look.
    preview = page.locator("#preview")
    expect(preview.locator(".page-title")).to_have_text("Replace a disk")
    expect(preview.locator("code")).to_have_text("zpool status")
    expect(preview.locator("h2")).to_contain_text("Swap it")
    expect(page.locator("#pane")).to_be_hidden()
    form.get_by_role("button", name="Add", exact=True).click()
    expect(page).to_have_url(re.compile(rf"^{server.url}/docs/\d+$"))
    expect(page.locator("h1.page-title")).to_have_text("Replace a disk")
    expect(page.locator(".asset-chip")).to_have_text(["pve1"])
    expect(page.locator(".page-meta .tag")).to_have_text(["hot-swap", "zfs"])
    expect(page.locator("#panel")).to_have_attribute("inert", "")


def connected(form):
    return form.locator('[data-chips="assets"] .chipin')


def test_a_link_in_the_text_connects_the_record(page, api):
    for name in ("pve1", "tank", "edge"):
        api.asset(name)
    doc = api.doc("Notes", "Already links to [[edge]].\n")
    page.goto(f"/docs/{doc}")
    form = open_panel(page, "e", "document")
    text = form.locator("textarea")
    expect(page.locator("#preview .wikilink")).to_have_count(1)
    text.press("Control+End")
    text.type("See [[pv")
    expect(page.locator(".suggest .pick")).to_have_count(1)
    page.keyboard.press("Enter")
    expect(connected(form)).to_have_text(["pve1"])  # what was linked before stays as it was left
    text.type(" and `[[tank]]`")
    expect(page.locator("#preview code")).to_have_text("[[tank]]")
    expect(connected(form)).to_have_text(["pve1"])
    # Taken out by hand, it stays out though its link is still there.
    connected(form).get_by_role("button").click()
    text.type(" and [[tank]]")
    expect(connected(form)).to_have_text(["tank"])
    # The link's own goes with the link, and not what was chosen by hand.
    field = form.get_by_label("Connected to", exact=True)
    field.fill("edge")
    page.locator(".suggest .pick").click()
    text.fill("Nothing linked")
    expect(connected(form)).to_have_text(["edge"])


def test_a_link_written_just_before_saving(page, api):
    api.asset("pve1")
    form = open_panel(page, "n", "document")
    form.get_by_label("Title").fill("Fast")
    form.locator("textarea").fill("See [[pve1]]")
    page.keyboard.press("Control+Enter")
    expect(page.locator(".asset-chip")).to_have_text(["pve1"])


def test_a_document_needs_a_title(page):
    form = open_panel(page, "n", "document")
    form.get_by_role("button", name="Add", exact=True).click()
    expect(form.locator("[data-error]")).to_have_text("Give it a title.")
    expect(form.locator('[type="submit"]')).to_be_enabled()


def test_editing_one(page, api):
    doc = api.doc("Before", "Old text", tags=["kept"])
    page.goto(f"/docs/{doc}")
    form = open_panel(page, "e", "document")
    expect(form.get_by_label("Title")).to_have_value("Before")
    form.get_by_label("Title").fill("After")
    form.locator("textarea").fill("New text")
    wait_for_reload(page, lambda: page.keyboard.press("Control+s"))
    expect(page.locator("h1.page-title")).to_have_text("After")
    expect(page.locator("#prose")).to_have_text("New text")
    expect(page.locator(".page-meta .tag")).to_have_text(["kept"])


def test_a_change_made_elsewhere_is_not_lost(page, api):
    doc = api.doc("Shared", "One")
    page.goto(f"/docs/{doc}")
    form = open_panel(page, "e", "document")
    form.locator("textarea").fill("Mine")
    api.post(f"/docs/{doc}", {"title": "Shared", "body": "Theirs", "version": 1})
    page.keyboard.press("Control+s")
    ask = page.locator("#ask-modal")
    expect(ask.locator("#ask-title")).to_have_text("Save over the newer version?")
    ask.get_by_role("button", name="Cancel").click()
    expect(ask).to_be_hidden()  # the keys are its own while it is open
    expect(form.locator("textarea")).to_have_value("Mine")
    page.keyboard.press("Control+s")
    wait_for_reload(page, lambda: ask.get_by_role("button", name="Save mine").click())
    expect(page.locator("#prose")).to_have_text("Mine")


def starting(page):
    """The form of a new document, its starters by name, and which is chosen."""
    form = open_panel(page, "n", "document")
    row = form.locator("#starters")
    return form, lambda name: row.get_by_role("button", name=name), row.locator("[aria-pressed=true]")


def test_going_between_the_starters(page):
    form, starter, chosen = starting(page)
    text = form.locator("textarea").first
    expect(chosen).to_have_text("Blank")
    starter("How-to").evaluate("button => button.click()")  # a real click may scroll to it first
    expect(text).to_have_value(re.compile("^## Before you start"))
    expect(chosen).to_have_text("How-to")
    for box in (".sidepanel-body", ".editor-flow"):
        expect(form.locator(box)).to_have_js_property("scrollTop", 0)
    # Nothing was written, so there is nothing to keep.
    starter("Change log").click()
    expect(form.locator(".editor-table")).to_have_count(1)
    starter("Runbook").click()
    expect(text).to_have_value(re.compile("^> .!WARNING"))
    expect(form.locator(".is-kept")).to_have_count(0)
    starter("Blank").click()
    expect(text).to_have_value("")


def test_what_was_written_in_a_starter_is_kept(page):
    form, starter, chosen = starting(page)
    text = form.locator("textarea").first
    text.fill("My own")
    starter("How-to").click()
    text.fill("Plug it in")
    starter("Runbook").click()
    expect(page.locator(".toast")).to_contain_text("Your text is kept under “How-to”")
    expect(form.locator(".is-kept")).to_have_text(["Blank", "How-to"])
    page.locator(".toast").get_by_role("button", name="Go back").click()
    expect(text).to_have_value("Plug it in")
    expect(chosen).to_have_text("How-to")
    starter("Blank").click()
    expect(text).to_have_value("My own")
    # The draft has all of them.
    page.keyboard.press("Escape")
    expect(form).to_have_count(0)
    open_panel(page, "n", "document")
    expect(text).to_have_value("My own")
    starter("How-to").click()
    expect(text).to_have_value("Plug it in")
    # Emptied, it can start afresh.
    text.fill("")
    starter("How-to").click()
    expect(text).to_have_value(re.compile("^## Before you start"))


def test_a_step_back_from_a_starter(page):
    form, starter, chosen = starting(page)
    text = form.locator("textarea").first
    starter("How-to").click()
    text.fill("Plug it in")
    starter("Runbook").click()
    page.keyboard.press("Control+z")
    expect(text).to_have_value("Plug it in")
    expect(chosen).to_have_text("How-to")
    page.keyboard.press("Control+Shift+z")
    expect(chosen).to_have_text("Runbook")
    starter("How-to").click()
    expect(text).to_have_value("Plug it in")


def test_a_link_to_what_is_not_written_yet(page, api, server):
    doc = api.doc("Index", "See [[Backups]].")
    page.goto(f"/docs/{doc}")
    page.locator("#prose").get_by_text("Backups").click()
    form = page.locator('#panel [data-form="document"]')
    expect(form.get_by_label("Title")).to_have_value("Backups")
    form.get_by_role("button", name="Add", exact=True).click()
    expect(page.locator("#pane h1.page-title")).to_have_text("Backups")
    expect(page.locator(".rail").get_by_role("link", name="Index")).to_be_visible()
    page.goto(f"/docs/{doc}")
    page.locator("#prose").get_by_role("link", name="Backups").click()
    expect(page).to_have_url(re.compile(r"/docs/\d+$"))


def test_ticking_a_task_saves_it(page, api):
    doc = api.doc("List", "- [ ] One\n- [x] Two")
    page.goto(f"/docs/{doc}")
    boxes = page.locator("#prose [data-task]")
    with page.expect_response(f"**/docs/{doc}/task"):
        boxes.nth(0).check()
    expect(boxes.nth(1)).to_be_enabled()
    with page.expect_response(f"**/docs/{doc}/task"):
        boxes.nth(1).uncheck()
    page.reload()
    expect(boxes.nth(0)).to_be_checked()
    expect(boxes.nth(1)).not_to_be_checked()


def test_a_task_changed_elsewhere_goes_back(page, api):
    doc = api.doc("List", "- [ ] One")
    page.goto(f"/docs/{doc}")
    api.post(f"/docs/{doc}", {"title": "List", "body": "Other", "version": 1})
    box = page.locator("#prose [data-task]")
    box.click()
    expect(page.locator("#toast")).to_have_class(re.compile("toast--error"))
    expect(box).not_to_be_checked()


def test_on_this_page_follows_the_reading(page, api):
    body = "\n\n".join(f"## Part {n}\n\n" + "Words. " * 300 for n in range(5))
    doc = api.doc("Long", body)
    page.goto(f"/docs/{doc}")
    here = page.locator(".toc-link.is-here")
    expect(here).to_have_text("Part 0")
    page.locator(".toc-link", has_text="Part 3").click()
    expect(here).to_have_text("Part 3")
    heading = page.locator("#prose h2", has_text="Part 3")
    bar = page.locator(".topbar").bounding_box()
    assert heading.bounding_box()["y"] >= bar["y"] + bar["height"]


def test_copying_code(new_page, api):
    doc = api.doc("Code", "```bash\nzpool status\n```")
    page = new_page(api, permissions=["clipboard-read", "clipboard-write"])
    page.goto(f"/docs/{doc}")
    copy = page.locator(".prose [data-copy-code]")
    page.locator(".prose .code").hover()
    copy.click()
    expect(copy).to_have_class(re.compile("is-copied"))
    assert page.evaluate("navigator.clipboard.readText()").strip() == "zpool status"
    expect(copy).not_to_have_class(re.compile("is-copied"), timeout=3000)


def test_text_is_shown_as_text(page, api):
    api.doc("<b>not bold</b>", "<img src=x onerror=alert(1)>")
    page.reload()
    open_record(page, "<b>not bold</b>")
    expect(page.locator("[onerror]")).to_have_count(0)


def test_on_a_phone_the_text_and_its_preview_take_turns(new_page, api):
    page = new_page(api, viewport=PHONE)
    page.goto("/")
    page.locator(".topbar").get_by_role("button", name="New document").click()
    form = page.locator('#panel [data-form="document"]')
    expect(form).to_be_visible()
    page.wait_for_timeout(300)  # it slides in
    box = page.locator("#panel").bounding_box()
    assert box["x"] == 0 and box["width"] >= PHONE["width"] - 10  # beside the scrollbar's gutter
    form.get_by_label("Title").fill("Phone")
    form.locator("textarea").fill("**Strong**")
    toggle = page.locator("#preview-toggle")
    toggle.click()
    expect(toggle).to_have_attribute("aria-pressed", "true")
    expect(form.locator(".panel-preview strong")).to_have_text("Strong")
    expect(form.locator("textarea")).to_be_hidden()
    toggle.click()
    expect(form.locator("textarea")).to_be_visible()
