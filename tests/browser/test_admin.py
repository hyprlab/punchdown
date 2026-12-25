"""Every admin action, from Settings."""

import re

from playwright.sync_api import expect

from .conftest import Api, open_settings, wait_for_reload

BOB = {"username": "bob@example.com", "password": "password1", "role": "viewer"}


def admin_section(page):
    page.get_by_role("button", name="Settings").click()
    page.locator('.settings-navitem[data-section="admin"]').click()
    expect(page.locator('.settings-pane[data-pane="admin"]')).to_be_visible()


def users_section(page):
    page.goto("/")
    open_settings(page, "users")


def row(page, username):
    return page.locator(f'.manage-item[data-username="{username}"]')


def test_registration(page, api, server):
    users_section(page)
    page.locator("#reg-open").uncheck()
    expect(page.locator("#toast")).to_have_text("Registration is closed")
    assert "Create an account" not in Api(server).http.get(server.url + "/login").text
    page.locator("#reg-open").check()
    expect(page.locator("#toast")).to_have_text("Registration is open")


def test_instance_settings(page, api):
    admin_section(page)
    page.fill("#inst-worker", "30")
    page.locator("#inst-worker").press("Tab")
    expect(page.locator("#toast")).to_have_text("Background interval saved")
    page.fill("#inst-perpage", "5")
    page.locator("#inst-perpage").press("Tab")
    expect(page.locator("#toast")).to_have_text("The page size must be between 10 and 500.")
    expect(page.locator("#toast")).to_have_class(re.compile(r"toast--error"))
    page.fill("#inst-perpage", "50")
    page.locator("#inst-perpage").press("Tab")
    expect(page.locator("#toast")).to_have_text("Page size saved")
    page.reload()
    expect(page.locator("#inst-worker")).to_have_value("30")
    expect(page.locator("#inst-perpage")).to_have_value("50")


def test_the_instance_counts(page, api):
    api.doc("One")
    api.asset("pve1")
    page.reload()
    admin_section(page)
    expect(page.locator(".admin-stats")).to_have_text("1 document · 1 hardware and software · 1 user")


def test_adding_a_user(page, api):
    users_section(page)
    page.fill("#au-name", "Grace")
    page.fill("#au-email", "admin@example.com")
    page.fill("#au-password", "password1")
    page.get_by_role("button", name="Add user").click()
    expect(page.locator("#au-error")).to_have_text("An account with that email already exists.")
    page.fill("#au-email", "grace@example.com")
    page.select_option("#au-role", "admin")
    wait_for_reload(page, lambda: page.get_by_role("button", name="Add user").click())
    expect(page.locator("#toast")).to_have_text("User created")
    # The reload brings the settings window back where it was.
    expect(page.locator("#settings-modal")).to_be_visible()
    expect(page.locator("#settings-section-title")).to_have_text("Users")
    grace = row(page, "grace@example.com")
    expect(grace.locator(".manage-title")).to_contain_text("Grace")
    expect(grace.get_by_label("Role of Grace")).to_have_value("admin")
    expect(page.locator(".admin-stats")).to_have_text("0 documents · 0 hardware and software · 2 users")


def test_resetting_a_password(page, api, server):
    api.post("/admin/users", BOB)
    users_section(page)
    prompts = []

    def answer(dialog):
        prompts.append(dialog.message)
        dialog.accept(answers.pop(0)) if answers[0] is not None else (answers.pop(0), dialog.dismiss())

    answers = [None, "short", "password9"]
    page.on("dialog", answer)
    button = row(page, "bob@example.com").get_by_role("button", name="Reset password")
    with page.expect_event("dialog"):
        button.click()
    page.wait_for_timeout(300)
    expect(page.locator("#toast")).to_be_hidden()
    button.click()
    expect(page.locator("#toast")).to_have_text("Passwords need at least 8 characters.")
    button.click()
    expect(page.locator("#toast")).to_have_text("Password reset for bob@example.com")
    assert prompts[0] == 'New password for "bob@example.com" (at least 8 characters):'
    Api(server).login("bob@example.com", "password9")


def test_changing_a_role(page, api):
    api.post("/admin/users", BOB)
    users_section(page)
    expect(row(page, "admin@example.com").get_by_label("Role of")).to_be_disabled()
    role = row(page, "bob@example.com").get_by_label("Role of")
    expect(role).to_have_value("viewer")
    for name, words in (("editor", "an editor"), ("admin", "an admin"), ("viewer", "a viewer")):
        role.select_option(name)
        expect(page.locator("#toast")).to_have_text(f"bob@example.com is now {words}")
    role.select_option("editor")
    expect(page.locator("#toast")).to_contain_text("editor")
    page.reload()
    expect(role).to_have_value("editor")


def test_what_new_accounts_start_as(page, api):
    users_section(page)
    expect(page.locator("#new-role input:checked")).to_have_value("viewer")
    with page.expect_response("**/admin/new-role"):
        page.locator("#new-role").get_by_text("Editor").click()
    page.reload()
    expect(page.locator("#new-role input:checked")).to_have_value("editor")
    expect(page.locator("#au-role")).to_have_value("editor")


def test_deleting_a_user(page, api):
    api.post("/admin/users", BOB)
    users_section(page)
    # The kit's own window asks first; Cancel leaves the user be.
    row(page, "bob@example.com").get_by_role("button", name="Delete user").click()
    ask = page.locator("#ask-modal")
    expect(ask).to_be_visible()
    expect(ask.locator("#ask-title")).to_have_text("Delete bob@example.com?")
    expect(ask.locator("#ask-text")).to_have_text(
        "What they wrote stays in the library. This can't be undone."
    )
    ask.get_by_role("button", name="Cancel").click()
    expect(ask).to_be_hidden()
    expect(row(page, "bob@example.com")).to_have_count(1)
    row(page, "bob@example.com").get_by_role("button", name="Delete user").click()
    wait_for_reload(page, lambda: ask.get_by_role("button", name="Delete").click())
    expect(page.locator("#toast")).to_have_text("Deleted bob@example.com")
    expect(row(page, "bob@example.com")).to_have_count(0)


def test_a_plain_account_has_no_admin_sections(new_page, api, server):
    api.post("/admin/users", BOB)
    bob = Api(server).login("bob@example.com", "password1")
    page = new_page(bob)
    page.goto("/")
    page.get_by_role("button", name="Settings").click()
    expect(page.locator(".settings-navitem")).to_have_text(["Appearance", "Account", "API tokens", "About"])
    expect(page.locator(".settings-nav-label")).to_have_text(["Preferences"])
    expect(page.locator("#reg-open")).to_have_count(0)
    expect(page.locator("#ts-form")).to_have_count(0)
