"""Documents: their page, their form, saving, and their list."""

import re

import pytest

from .conftest import add, write


def html(client, url: str) -> str:
    resp = client.get(url)
    assert resp.status_code == 200, url
    return resp.get_data(as_text=True)


def titles(page: str) -> list[str]:
    return re.findall(r'class="card-link" href="[^"]*">([^<]*)<', page)


# ———— Saving ————


@pytest.mark.parametrize(
    "body, error",
    [
        ({}, "Give it a title."),
        ({"title": "  "}, "Give it a title."),
        ({"title": "x" * 201}, "The title can be at most 200 characters."),
        (
            {"title": "x", "body": "y" * 1_000_001},
            "This is too long for one document. Split it into several and link them.",
        ),
        ({"title": "x", "tags": ["t" * 81]}, "A tag can be at most 80 characters."),
        ({"title": "x", "tags": [f"t{n}" for n in range(41)]}, "A record can have at most 40 tags."),
    ],
)
def test_what_is_refused(client, post, admin, body, error):
    resp = post("/docs", body)
    assert resp.status_code == 400 and resp.get_json() == {"error": error}
    assert "0" not in html(client, "/docs?partial=1") or titles(html(client, "/docs?partial=1")) == []


def test_a_document_and_its_page(client, post, admin):
    server = add(post, "pve1")
    first = write(post, "Backup schedule", "Nightly, see [[Restore]].", assets=[server], tags=["Back up"])
    second = write(
        post, "Restore", "## Find it\n\nText #zfs\n\n## Then\n\n- [ ] Do it", assets=[server, "x", 99]
    )
    page = html(client, f"/docs/{second}")
    assert "<title>Restore · Punchdown</title>" in page
    assert f'href="/assets/{server}"' in page and 'href="/tags/zfs"' in page
    assert "On this page" in page and "Linked from" in page and "Backup schedule" in page
    page = html(client, f"/docs/{first}")
    assert f'<a class="wikilink" href="/docs/{second}">Restore</a>' in page
    assert 'href="/tags/back-up"' in page


def test_related_documents_share_a_subject_or_a_tag(client, post, admin):
    server = add(post, "pve1")
    write(post, "By asset", assets=[server])
    write(post, "By tag", tags=["disk"])
    write(post, "Neither")
    linked = write(post, "Linked", tags=["disk"])
    main = write(post, "Main", "See [[Linked]]", assets=[server], tags=["disk"])
    rail = html(client, f"/docs/{main}").partition("Related")[2].partition("</aside>")[0]
    assert "By asset" in rail and "pve1" in rail and "By tag" in rail and "#disk" in rail
    assert "Neither" not in rail and "Linked" not in rail  # its text already links there
    assert linked


def test_editing(client, post, admin):
    document = write(post, "Before", "Old", tags=["one"])
    resp = post(f"/docs/{document}", {"title": "After", "body": "New #two", "tags": [], "version": 1})
    assert resp.get_json() == {"ok": True, "url": f"/docs/{document}", "id": document, "version": 2}
    page = html(client, f"/docs/{document}")
    assert "After" in page and "/tags/two" in page and "/tags/one" not in page


def test_an_older_form_is_refused_unless_it_insists(client, post, admin):
    document = write(post, "Shared")
    post(f"/docs/{document}", {"title": "Theirs", "version": 1})
    stale = post(f"/docs/{document}", {"title": "Mine", "version": 1})
    assert stale.status_code == 409
    assert stale.get_json() == {"error": "This was changed somewhere else since you opened it."}
    assert "Theirs" in html(client, f"/docs/{document}")
    assert post(f"/docs/{document}", {"title": "Mine", "version": 1, "force": True}).status_code == 200


def test_saving_keeps_a_subject_that_is_in_the_trash(client, post, admin):
    server = add(post, "pve1")
    document = write(post, "About it", assets=[server])
    post(f"/records/asset/{server}/delete")
    assert "pve1" not in html(client, f"/docs/{document}")
    post(f"/docs/{document}", {"title": "About it, edited", "assets": []})
    post(f"/records/asset/{server}/restore")
    assert "About it, edited" in html(client, f"/assets/{server}")


# ———— The checkboxes on the page ————


def test_ticking_a_task(client, post, admin):
    document = write(post, "List", "Intro\n\n- [ ] One\n- [x] Two")
    assert 'data-task="2"' in html(client, f"/docs/{document}")
    assert post(f"/docs/{document}/task", {"line": 2, "done": True}).get_json() == {"ok": True, "version": 2}
    assert post(f"/docs/{document}/task", {"line": 3, "done": False}).status_code == 200
    form = html(client, f"/docs/{document}/form")
    assert "- [x] One\n- [ ] Two" in form


@pytest.mark.parametrize("line", [0, -1, 50, "2", None])
def test_a_task_that_moved(post, admin, line):
    document = write(post, "List", "Intro\n\n- [ ] One")
    resp = post(f"/docs/{document}/task", {"line": line, "done": True})
    assert resp.status_code == 409


# ———— The form and the preview ————


def test_the_form(client, post, admin):
    server = add(post, "pve1")
    blank = html(client, f"/docs/form?asset={server}&title=Fans&tag=noise")
    assert 'value="Fans"' in blank and "pve1" in blank and "noise" in blank and "Runbook" in blank
    document = write(post, "Mine", "Text #written", tags=["given"])
    form = html(client, f"/docs/{document}/form")
    assert "Text #written</textarea>" in form and "given" in form and "Runbook" not in form


def test_the_preview_renders_and_saves_nothing(client, post, admin):
    resp = post("/docs/preview", {"body": "**Bold** <script>alert(1)</script>"})
    assert "<strong>Bold</strong>" in resp.get_json()["html"] and "<script" not in resp.get_json()["html"]
    assert post("/docs/preview", {}).get_json() == {"ok": True, "html": "", "linked": []}


def test_the_preview_says_what_the_text_links_to(client, post, admin):
    server, nas = add(post, "pve1"), add(post, "tank", "nas")
    gone = add(post, "Gone")
    post(f"/records/asset/{gone}/delete")
    write(post, "Both")
    add(post, "Both")
    text = f"[[PVE1#Disks|its disks]], [that one](/assets/{nas}), [[pve1]], [[Both]], [[Nobody]], [[Gone]]"
    linked = post("/docs/preview", {"body": text}).get_json()["linked"]
    assert linked == [
        {"value": server, "label": "pve1", "icon": "kind-server"},
        {"value": nas, "label": "tank", "icon": "kind-nas"},
    ]  # a document wins over hardware of the same name
    assert post("/docs/preview", {"body": "`[[pve1]]`"}).get_json()["linked"] == []


def test_the_markdown_page(client, admin):
    page = html(client, "/docs/markdown")
    assert "What Markdown can do" in page and 'class="callout' in page


# ———— The list ————


def test_an_empty_library_says_how_to_start(client, post, second_user):
    assert "Add what you have" in html(client, "/")
    assert "Nothing has been added to this library yet." in html(second_user[0], "/")
    write(post, "First")
    assert "Add what you have" not in html(client, "/?partial=1")


def test_filters_and_sorts(client, post, admin):
    server = add(post, "pve1")
    write(post, "Bravo", assets=[server])
    alpha = write(post, "Alpha", tags=["x"])
    write(post, "Charlie", assets=[server], tags=["x"])
    post(f"/records/document/{alpha}/pin", {"pinned": True})
    # Pinned, then last edited.
    assert titles(html(client, "/docs?partial=1")) == ["Alpha", "Charlie", "Bravo"]
    assert titles(html(client, "/docs?partial=1&sort=oldest")) == ["Alpha", "Bravo", "Charlie"]
    assert titles(html(client, "/docs?partial=1&sort=title&view=list")) == ["Alpha", "Bravo", "Charlie"]
    assert titles(html(client, "/docs?partial=1&filter=pinned")) == ["Alpha"]
    assert titles(html(client, "/docs?partial=1&filter=loose")) == ["Alpha"]
    assert titles(html(client, "/docs?partial=1&filter=untagged")) == ["Bravo"]
    assert len(titles(html(client, "/docs?partial=1&filter=nonsense&sort=nonsense&view=mosaic"))) == 3


def test_views(client, post, admin):
    write(post, "Shown")
    assert 'class="grid--list grid--documents"' in html(client, "/docs")
    assert 'class="grid--cards"' in html(client, "/docs?view=cards")
    post("/settings", {"view_mode": "cards"})
    assert 'class="grid--cards"' in html(client, "/docs")


def test_paging(client, post, admin):
    post("/admin/instance", {"items_per_page": 10})
    for n in range(12):
        write(post, f"Item {n:02d}")
    first = html(client, "/docs?sort=title")
    assert titles(first)[-1] == "Item 09" and 'data-page="2"' in first
    second = html(client, "/docs?sort=title&page=2&partial=1")
    assert titles(second) == ["Item 10", "Item 11"] and "That's everything." in second
    assert "<aside" not in second and "<html" not in second
    assert titles(html(client, "/docs?sort=title&page=abc&partial=1"))[0] == "Item 00"


def test_a_card_starts_with_its_sentences(client, post, admin):
    write(post, "Card", "# Heading\n\n| a | b |\n| --- | --- |\n| 1 | 2 |\n\n```sh\nrm\n```\n\nThe point.")
    write(post, "Only code", "```sh\nzpool status\n```")
    page = html(client, "/docs?partial=1&view=cards")
    assert '<p class="card-dek">The point.</p>' in page and '<p class="card-dek">zpool status</p>' in page
