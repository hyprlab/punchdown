"""Markdown to HTML, for documents, notes and the live preview: one renderer,
so the preview is the page.

CommonMark with GitHub's tables, strikethrough, task lists and bare links,
footnotes, ==highlights==, callouts (> [!NOTE]), [[links]] to other records
and #tags. HTML typed into a document is allowed only as far as
sanitize_html() lets it. What this module adds on top it writes itself,
escaped. The rules are in markdown_rules.py.
"""

from dataclasses import dataclass, field
from html import escape
from urllib.parse import quote

from flask import url_for
from markdown_it import MarkdownIt
from markupsafe import Markup
from mdit_py_plugins.footnote import footnote_plugin
from pygments import highlight
from pygments.formatters import HtmlFormatter
from pygments.lexers import get_lexer_by_name
from pygments.util import ClassNotFound

from . import markdown_rules as rules
from .icons import icon
from .links import WIKI, resolve
from .sanitize import sanitize_html

FORMATTER = HtmlFormatter(nowrap=True, classprefix="hl-")
SUMMARY = 280
READ = 2000


@dataclass
class Rendered:
    html: Markup
    # (level, id, words) for each heading: "On this page".
    toc: list[tuple[int, str, str]] = field(default_factory=list)


def render(text: str) -> Rendered:
    env = {
        "targets": resolve({m.group(1) for m in WIKI.finditer(text)}) if "[[" in text else {},
        "toc": [],
        "slugs": set(),
    }
    html = PARSER.render(text or "", env)
    return Rendered(Markup(html), env["toc"])


def plain(text: str) -> str:
    """The words alone, for the search index and a card's first lines."""
    return _said(_parse(text))


def summary(text: str) -> str:
    """How a text starts, in its sentences: a heading, a table or a block of
    code says little in a card. Only that much is parsed: a list shows forty."""
    tokens, kept, inside = _parse(text[:READ]), [], None
    for token in tokens:
        if inside:
            inside = None if token.type == inside else inside
        elif token.type in ("heading_open", "table_open"):
            inside = token.type.replace("_open", "_close")
        elif token.type != "fence":
            kept.append(token)
    return (_said(kept) or _said(tokens))[:SUMMARY]


def _parse(text: str) -> list:
    return PARSER.parse(text or "", {"targets": {}, "toc": [], "slugs": set()})


def _said(tokens) -> str:
    words = []
    for token in tokens:
        if token.type == "fence":
            words.append(token.content)
        for child in token.children or ():
            words.append(" " if child.type in ("softbreak", "hardbreak") else _words(child))
        if token.type == "inline":
            words.append("\n")
    return " ".join("".join(words).split())


def _words(token) -> str:
    if token.type == "image":
        return token.content
    if token.type in ("text", "code_inline"):
        return token.content
    if token.type in ("wiki", "hashtag"):
        return token.meta["words"]
    return ""


# ———— What is drawn differently from the parser's own HTML ————


def _fence(self, tokens, idx, options, env):
    token = tokens[idx]
    language = (token.info or "").split()[0] if (token.info or "").strip() else ""
    try:
        code = highlight(token.content, get_lexer_by_name(language.lower()), FORMATTER)
    except ClassNotFound:
        code = escape(token.content)
    label = f'<span class="code-lang">{escape(language)}</span>' if language else ""
    return (
        f'<div class="code">{label}<button type="button" class="iconbtn iconbtn--sm code-copy" data-copy-code '
        f'aria-label="Copy the code" title="Copy">{icon("copy")}</button>'
        f"<pre><code>{code}</code></pre></div>\n"
    )


def _raw_html(self, tokens, idx, options, env):
    return sanitize_html(tokens[idx].content)


def _table_open(self, tokens, idx, options, env):
    return '<div class="table-scroll"><table>\n'


def _table_close(self, tokens, idx, options, env):
    return "</table></div>\n"


def _link_open(self, tokens, idx, options, env):
    token = tokens[idx]
    if str(token.attrGet("href") or "").startswith(("http://", "https://")):
        token.attrSet("target", "_blank")
        token.attrSet("rel", "noopener noreferrer")
    return self.renderToken(tokens, idx, options, env)


def _image(self, tokens, idx, options, env):
    tokens[idx].attrSet("loading", "lazy")
    tokens[idx].attrSet("alt", self.renderInlineAsText(tokens[idx].children or [], options, env))
    image = self.renderToken(tokens, idx, options, env)
    if _in_link(tokens[:idx]):
        return image
    # To look at closely (lightbox.js), or in a tab of its own.
    source = escape(tokens[idx].attrGet("src") or "")
    return f'<a data-photo href="{source}" target="_blank" rel="noopener noreferrer">{image}</a>'


def _in_link(before) -> bool:
    """Whether what comes after these is in a link, of Markdown's or of HTML's."""
    inside = False
    for token in before:
        tag = token.content.lower() if token.type == "html_inline" else ""
        if token.type == "link_open" or tag.startswith(("<a ", "<a>")):
            inside = True
        elif token.type == "link_close" or tag.startswith("</a"):
            inside = False
    return inside


def _wiki(self, tokens, idx, options, env):
    """A link to the record, or to write the one that is missing."""
    meta = tokens[idx].meta
    words = escape(meta["words"])
    if meta["url"]:
        return f'<a class="wikilink" href="{escape(meta["url"])}">{words}</a>'
    title = quote(meta["name"])
    return (
        f'<a class="wikilink is-missing" href="{url_for("documents.index", new=meta["name"])}" '
        f'data-panel="{url_for("documents.form")}?title={title}" title="Not written yet">{words}</a>'
    )


def _hashtag(self, tokens, idx, options, env):
    meta = tokens[idx].meta
    return f'<a class="hashtag" href="{url_for("tags.page", name=meta["tag"])}">{escape(meta["words"])}</a>'


def _task(self, tokens, idx, options, env):
    meta = tokens[idx].meta
    checked = " checked" if meta["done"] else ""
    return f'<input type="checkbox" data-task="{meta["line"]}" aria-label="Done"{checked}> '


def _callout_title(self, tokens, idx, options, env):
    meta = tokens[idx].meta
    return f'<p class="callout-title">{icon("callout-" + meta["style"])}{escape(meta["title"])}</p>\n'


def _build() -> MarkdownIt:
    md = MarkdownIt("commonmark", {"html": True, "linkify": True})
    md.enable(["table", "strikethrough", "linkify"])
    # Only written-out addresses: "README.md" and "10.0.1.5" are not links.
    md.linkify.set({"fuzzy_link": False, "fuzzy_email": False, "fuzzy_ip": False})
    md.use(footnote_plugin)
    rules.install(md)
    drawn = {
        "fence": _fence,
        "html_block": _raw_html,
        "html_inline": _raw_html,
        "table_open": _table_open,
        "table_close": _table_close,
        "link_open": _link_open,
        "image": _image,
        "wiki": _wiki,
        "hashtag": _hashtag,
        "task": _task,
        "callout_title": _callout_title,
    }
    for name, draw in drawn.items():
        md.add_render_rule(name, draw)
    return md


PARSER = _build()
