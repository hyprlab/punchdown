"""Settings > Tags, Backups, Encryption and API tokens, in the browser."""

from pathlib import Path

import pytest
from playwright.sync_api import expect

from .conftest import open_settings, wait_for_reload


@pytest.fixture()
def section(page):
    """section("tags"): the settings window opened at it, on a fresh page."""

    def open_at(name):
        page.goto("/")
        open_settings(page, name)
        return page.locator(f'.settings-pane[data-pane="{name}"]')

    return open_at


def saying(page, words):
    expect(page.locator("#toast")).to_contain_text(words)


def answer(page, name):
    page.locator("#ask-modal").get_by_role("button", name=name, exact=True).click()


# ———— Tags ————


def tags(page) -> list[str]:
    return [row.get_attribute("data-tag") for row in page.locator("#tag-list [data-tag]").all()]


def test_making_and_removing_a_tag(page, api, section):
    pane = section("tags")
    pane.get_by_label("New tag").fill("12")
    pane.get_by_role("button", name="Add").click()
    expect(pane.locator("#tag-new-error")).to_contain_text("at least one letter")
    pane.get_by_label("New tag").fill("Off site")
    wait_for_reload(page, lambda: page.keyboard.press("Enter"))
    saying(page, "Added #off-site")
    assert tags(page) == ["off-site"]
    pane.get_by_role("button", name="Remove off-site").click()
    wait_for_reload(page, lambda: answer(page, "Remove the tag"))
    saying(page, "Removed #off-site")
    assert tags(page) == []


def test_renaming_a_tag_in_place(page, api, section):
    api.doc("One", "About #old", tags=["other"])
    pane = section("tags")
    name = pane.get_by_label("Name of old")
    name.fill("thrown away")
    name.press("Escape")
    expect(name).to_have_value("old")
    expect(page.locator("#settings-modal")).to_be_visible()
    name.fill("New Name")
    wait_for_reload(page, lambda: name.press("Enter"))
    saying(page, "Renamed to #new-name")
    assert tags(page) == ["new-name", "other"]


def test_joining_two_tags_asks_first(page, api, section):
    api.doc("One", tags=["a1", "b1"])
    name = section("tags").get_by_label("Name of a1")
    name.fill("b1")
    name.press("Enter")
    expect(page.locator("#ask-title")).to_have_text("Join #a1 and #b1?")
    answer(page, "Cancel")
    expect(name).to_have_value("a1")
    # The kit's question hears that it closed a moment later, and would take
    # that for the answer to one asked again faster than anyone can.
    page.wait_for_timeout(300)
    name.fill("b1")
    name.press("Enter")
    wait_for_reload(page, lambda: answer(page, "Join them"))
    saying(page, "Joined with #b1")
    assert tags(page) == ["b1"]


def test_finding_a_tag(page, api, section):
    api.doc("Many", tags=[f"tag-{n}" for n in range(13)])
    pane = section("tags")
    pane.get_by_label("Find a tag").fill("tag 12")
    expect(pane.locator("[data-tag]:visible")).to_have_count(1)
    pane.get_by_label("Find a tag").fill("")
    expect(pane.locator("[data-tag]:visible")).to_have_count(13)


# ———— Backups ————


def test_backing_up_and_going_back(page, api, section, tmp_path):
    api.doc("Before")
    pane = section("backups")
    wait_for_reload(page, lambda: pane.get_by_role("button", name="Back up now").click())
    saying(page, "Backed up")
    row = pane.locator("[data-backup-name]")
    expect(row).to_contain_text("1 document, 0 hardware and software, 0 files")
    with page.expect_download() as download:
        row.get_by_role("link", name="Download").click()
    copy = tmp_path / "copy.tar.gz"
    download.value.save_as(copy)
    api.doc("After")
    row.get_by_role("button", name="Restore").click()
    expect(page.locator("#ask-title")).to_contain_text("Go back to")
    wait_for_reload(page, lambda: answer(page, "Restore"))
    saying(page, "Restored")
    expect(pane.locator("[data-backup-name]")).to_have_count(2)
    expect(pane.locator(".chip")).to_have_text(["Before a restore", "Made by hand"])
    pane.locator("[data-backup-name]").first.get_by_role("button", name="Delete").click()
    wait_for_reload(page, lambda: answer(page, "Delete"))
    expect(pane.locator("[data-backup-name]")).to_have_count(1)
    page.goto("/docs")
    expect(page.locator("#content, main").first).to_contain_text("Before")
    expect(page.get_by_text("After", exact=True)).to_have_count(0)


def test_restoring_from_a_file(page, api, section, tmp_path):
    api.doc("Before")
    name = api.post("/admin/backups")["name"]
    copy = tmp_path / "copy.tar.gz"
    copy.write_bytes(api.http.get(f"{api.base}/admin/backups/{name}").content)
    api.post(f"/admin/backups/{name}/delete")
    api.doc("After")
    pane = section("backups")
    expect(pane).to_contain_text("No backups yet.")
    choose = pane.get_by_text("Restore from a file")
    for reply, words, titles in (
        ("Cancel", "Not restored. The file is in the list.", ["After", "Before"]),
        ("Restore", "Restored", ["Before"]),
    ):
        with page.expect_file_chooser() as chooser:
            choose.click()
        chooser.value.set_files(copy)
        expect(page.locator("#ask-title")).to_contain_text("Go back to")
        wait_for_reload(page, lambda reply=reply: answer(page, reply))
        saying(page, words)
        for title in ("After", "Before"):
            assert (title in page.request.get("/docs?partial=1").text()) is (title in titles)
    expect(pane.locator(".chip", has_text="Uploaded")).to_have_count(2)


def test_a_file_that_is_no_backup(page, section):
    pane = section("backups")
    page.locator("#backup-file").set_input_files(
        {"name": "a.gz", "mimeType": "application/gzip", "buffer": b"no"}
    )
    expect(pane.locator("#backup-error")).to_have_text("This isn't a Punchdown backup.")


def test_the_schedule(page, section):
    pane = section("backups")
    pane.get_by_label("Back up by itself every").select_option("Week")
    saying(page, "Saved")
    pane.get_by_label("Automatic backups to keep").fill("0")
    page.keyboard.press("Tab")
    saying(page, "The number of backups to keep must be between 1 and 365.")
    page.reload()
    expect(pane.get_by_label("Back up by itself every")).to_have_value("168")


# ———— Encryption ————


def test_the_key(page, api, server, section, tmp_path):
    asset = api.asset("pve1", credentials=[{"label": "SSH", "username": "root", "password": "hunter2"}])
    pane = section("encryption")
    expect(pane.locator(".notice")).to_contain_text("Keep a copy of the key somewhere else.")
    pane.get_by_role("button", name="Download the key").click()
    expect(pane.get_by_label("Your password")).to_be_focused()
    page.keyboard.type("not mine")
    page.keyboard.press("Enter")
    expect(pane.locator("#key-copy .form-error")).to_have_text("That isn't your password.")
    pane.get_by_label("Your password").fill("password1")
    with page.expect_download() as download:
        pane.get_by_role("button", name="Sign in and download").click()
    assert download.value.suggested_filename == "secrets.key"
    expect(pane.locator("#key-copy")).to_be_hidden()
    expect(pane.get_by_label("Your password")).to_have_value("")
    copy = tmp_path / "copy.key"
    download.value.save_as(copy)
    for file in Path(tmp_path).rglob("secrets.key"):
        file.unlink()
    pane = section("encryption")
    expect(pane.locator(".notice--danger")).to_contain_text("can't be read with the key in use")
    pane.get_by_role("button", name="Put a key back").click()
    pane.get_by_label("Or paste it").fill("nonsense")
    pane.get_by_role("button", name="Put it back").click()
    expect(pane.locator("#key-form .form-error")).to_contain_text("isn't an encryption key")
    pane.locator("#key-file").set_input_files(copy)
    expect(pane.get_by_label("Or paste it")).to_have_value(copy.read_text().strip())
    wait_for_reload(page, lambda: pane.get_by_role("button", name="Put it back").click())
    saying(page, "The key is back")
    page.goto(f"/assets/{asset}")
    page.locator("[data-login-show]").click()
    expect(page.locator("[data-login] output").last).to_have_text("hunter2")
    expect(section("encryption")).to_contain_text("pve1 · SSH")


# ———— API tokens ————


def test_a_token(page, api, section):
    pane = section("tokens")
    pane.get_by_label("What it is for").fill("Assistant")
    pane.get_by_text("Read and change").first.click()
    pane.get_by_role("button", name="Make a token").click()
    expect(pane.locator("#token-text")).to_contain_text("pd_")
    token = pane.locator("#token-text").text_content()
    expect(pane.locator("#token-setup")).to_contain_text(f"Bearer {token}")
    headers = {"Authorization": f"Bearer {token}"}
    made = page.request.post("/api/v1/documents", headers=headers, data={"title": "From a script"})
    assert made.ok
    # Closing the window is the end of seeing it.
    wait_for_reload(page, lambda: page.keyboard.press("Escape"))
    pane = section("tokens")
    expect(page.locator("body")).not_to_contain_text(token)
    expect(pane.locator("[data-token]")).to_contain_text("Assistant")
    pane.get_by_role("button", name="Revoke").click()
    wait_for_reload(page, lambda: answer(page, "Revoke"))
    expect(pane.locator("[data-token]")).to_have_count(0)
    assert page.request.get("/api/v1/me", headers=headers).status == 401


def test_the_way_to_the_importer(page, section):
    section("import").get_by_role("link", name="Import from Hyprvolt").click()
    expect(page.locator("h1.page-title")).to_have_text("Import from Hyprvolt")
