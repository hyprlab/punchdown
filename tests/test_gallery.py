"""The UI kit gallery: for admins only, and complete. Every class the
stylesheets define is on the page, so a new component can't be added to the
kit (or the app's own styles) without a specimen in the gallery."""

import re
from pathlib import Path

import pytest

STATIC = Path(__file__).resolve().parent.parent / "punchdown" / "static"

# A class set only for a moment by the scripts, or on a page's outer frame,
# so not one a specimen can show standing still.
EXEMPT = {
    "is-closing": "set while a slideout slides out",
    "is-leaving": "set while a toast fades out",
    "is-restoring": "set for a moment as a dialog reopens after a reload",
    "is-showing-pane": "settings on a phone, while a section is shown",
    "auth-body": "the sign-in and setup pages' body",
    "auth-wrap": "the sign-in and setup pages' outer column",
    "is-opening": "set while the panel slides in",
    "is-loading": "set while the panel fetches its form",
    "is-widening": "set while the panel's edge is dragged",
    "is-dropping": "set while a file is over the editor",
    "shows-preview": "set while a narrow screen shows the preview in the panel",
}
# Prefixes of classes someone else names.
FOREIGN = ("hl-",)  # Pygments' tokens: the code in the Markdown specimen has some


def stylesheet_classes() -> dict[str, str]:
    """Every class a selector names, in the kit's stylesheets and the app's,
    with the file that first names it. The gallery's own are left out."""
    found = {}
    for sheet in sorted(STATIC.glob("ui/css/*.css")) + sorted(STATIC.glob("css/*.css")):
        if sheet.name == "gallery.css":
            continue
        text = re.sub(r"/\*.*?\*/", "", sheet.read_text(), flags=re.S)
        text = re.sub(r"url\([^)]*\)|\"[^\"]*\"", "", text)
        for selector in re.findall(r"([^{}]+)\{", text):
            for name in re.findall(r"\.([a-zA-Z_][\w-]*)", selector):
                found.setdefault(name, sheet.relative_to(STATIC).as_posix())
    return found


def page_classes(html: str) -> set[str]:
    return {name for attr in re.findall(r'class="([^"]*)"', html) for name in attr.split()}


def test_an_admin_sees_every_section(client, admin):
    resp = client.get("/ui-kit")
    assert resp.status_code == 200
    html = resp.get_data(as_text=True)
    sections = re.findall(r'<section class="gal-section" id="gal-([\w-]+)"', html)
    assert sections == [
        *("colors", "type", "shape", "icons", "buttons", "fields", "labels"),
        *("sidebar", "topbar", "dialogs", "settings", "pages", "layout", "rules"),
        *("library", "record", "writing"),
    ]
    # Each is listed down the sidebar, in the same order.
    assert re.findall(r'data-gallery-nav="([\w-]+)"', html) == sections


def test_every_stylesheet_class_has_a_specimen(client, admin):
    shown = page_classes(client.get("/ui-kit").get_data(as_text=True))
    missing = sorted(
        f"{sheet}: .{name}"
        for name, sheet in stylesheet_classes().items()
        if name not in shown and name not in EXEMPT and not name.startswith(FOREIGN)
    )
    where = "templates/ui/gallery/, or partials/gallery/ for the app's own"
    assert not missing, f"no specimen in {where}: " + ", ".join(missing)


def test_every_exemption_is_still_a_class():
    assert set(EXEMPT) <= set(stylesheet_classes())


def test_every_icon_is_shown(client, admin):
    from punchdown.icons import PATHS

    html = client.get("/ui-kit").get_data(as_text=True)
    for name in PATHS:
        assert f"</svg>{name}</span>" in html


def test_the_kit_version_is_in_the_title(app, client, admin):
    import json

    version = json.loads((STATIC / "ui" / "kit.json").read_text())["version"]
    assert f'<span class="title-chip">{version}</span>' in client.get("/ui-kit").get_data(as_text=True)


def test_the_dock_and_about_link_an_admin_to_it(client, admin):
    assert client.get("/").get_data(as_text=True).count('href="/ui-kit"') == 2


def test_nothing_links_anyone_else(second_user):
    other, _token = second_user
    assert 'href="/ui-kit"' not in other.get("/").get_data(as_text=True)


def test_anyone_else_is_refused(second_user):
    other, _token = second_user
    assert other.get("/ui-kit").status_code == 403


@pytest.mark.usefixtures("admin")
def test_signed_out_goes_to_sign_in(app):
    resp = app.test_client().get("/ui-kit")
    assert resp.status_code == 302
    assert "/login" in resp.headers["Location"]
