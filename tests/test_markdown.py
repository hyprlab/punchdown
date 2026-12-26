"""Rendering Markdown: this app's own syntax, and nothing unsafe."""

import pytest

from punchdown import markdown

from .conftest import add


@pytest.fixture()
def render(app):
    def go(text: str) -> str:
        with app.test_request_context():
            return str(markdown.render(text).html)

    return go


@pytest.mark.parametrize(
    "text, expected",
    [
        ("==lit== a == b", "<mark>lit</mark> a == b"),
        ("#backup, #42", '<a class="hashtag" href="/tags/backup">#backup</a>, #42'),
        ("[[Nowhere|these words]]", ">these words</a>"),
        ("~~old~~", "<s>old</s>"),
        ("https://example.com", '<a href="https://example.com"'),
        ("- [ ] Do", 'type="checkbox" data-task="0"'),
        ("> [!TIP]\n> Do", 'class="callout callout--tip"'),
        ("> [!WARNING] Mind it\n> Do", "Mind it</p>"),
        ("> Said", "<blockquote>"),
        ("> [!NONSENSE]\n> Do", "<blockquote>"),
        ("```python\ndef x(): pass\n```", 'class="hl-k"'),
        ("```nonsense\na < b\n```", "a &lt; b"),
        ("```\nplain\n```", "plain"),
        ("| a |\n| --- |\n| 1 |", 'class="table-scroll"'),
        ("A[^1]\n\n[^1]: Note", 'class="footnotes"'),
        ("<kbd>Ctrl</kbd>", "<kbd>Ctrl</kbd>"),
        ("[[unclosed", "[[unclosed"),
        ("==unclosed", "==unclosed"),
        ("a#b", "a#b"),
        ("![A plan](/files/x/plan.png)", '<img src="/files/x/plan.png"'),
    ],
)
def test_what_is_drawn(render, admin, text, expected):
    assert expected in render(text)


@pytest.mark.parametrize(
    "text",
    [
        "<script>alert(1)</script>",
        "<img src=x onerror=alert(1)>",
        "[x](javascript:alert(1))",
        '<a href="javascript:alert(1)">x</a>',
        "[[<img src=x onerror=alert(1)>]]",
        "> [!NOTE] <script>alert(1)</script>",
        "```<script>\nx\n```",
        '<iframe src="https://example.com"></iframe>',
        "<style>body{display:none}</style>",
    ],
)
def test_nothing_unsafe(render, admin, text):
    html = render(text)
    for bad in (
        "<script",
        "<iframe",
        "<style",
        'href="javascript',
        "<img src=x onerror",
        '<img src="x" onerror',
    ):
        assert bad not in html


def test_headings_get_an_anchor_each(app):
    with app.test_request_context():
        rendered = markdown.render("# Find *it*\n\n## Find it\n\n## !!!")
    assert [(level, words) for level, _id, words in rendered.toc] == [
        (1, "Find it"),
        (2, "Find it"),
        (2, "!!!"),
    ]
    ids = [anchor for _level, anchor, _words in rendered.toc]
    assert len(set(ids)) == 3 and all(f'id="{anchor}"' in rendered.html for anchor in ids)


def test_a_link_to_a_heading(render, post, admin):
    server = add(post, "pve1")
    assert f'href="/assets/{server}#s-disks"' in render("[[pve1#Disks]]")


def test_the_words_alone():
    text = "# Title\n\n**Bold** [[pve1|it]] and #tag `code`\n\n```\nblock\n```\n![alt](x.png)"
    assert markdown.plain(text) == "Title Bold it and #tag code block alt"
    assert markdown.plain("") == ""


def test_an_image_opens_to_look_at(app):
    with app.test_request_context():
        html = markdown.render("![A plan](/files/x/plan.png)").html
        assert html.startswith('<p><a data-photo href="/files/x/plan.png" target="_blank"')
        linked = "[![A](/a.png)](/docs/1) ![B](/b.png)", '<a href="/docs/1">![A](/a.png)</a> ![B](/b.png)'
        for text in linked:  # one in a link goes where that goes
            shown = markdown.render(text).html
            assert shown.count("data-photo") == 1 and 'data-photo href="/b.png"' in shown
