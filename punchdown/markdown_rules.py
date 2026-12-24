"""The parsing rules Punchdown adds to Markdown: [[links]], #tags,
==highlights==, heading anchors, task lists and callouts. How each is drawn
is in markdown.py."""

import re

from markdown_it import MarkdownIt
from markdown_it.token import Token

from . import tagging
from .links import WIKI, key

HASHTAG = re.compile(r"#[\w][\w/-]*")
TASK = re.compile(r"\[([ xX])\]\s+")
CALLOUT = re.compile(r"\[!(\w+)\][+-]?[ \t]*([^\n]*)\n?")
# What people write, from GitHub's and Obsidian's names, to the five drawn.
CALLOUTS = {
    **dict.fromkeys(("note", "info", "abstract", "summary", "example", "quote", "todo", "question"), "note"),
    **dict.fromkeys(("tip", "hint", "success", "check", "done"), "tip"),
    **dict.fromkeys(("important",), "important"),
    **dict.fromkeys(("warning", "attention", "caution"), "warning"),
    **dict.fromkeys(("danger", "error", "bug", "failure"), "danger"),
}


def slug(words: str) -> str:
    """A heading's id. The prefix keeps it from meeting an id of the page's own."""
    return "s-" + ("-".join(re.findall(r"\w+", words.lower())) or "section")


def install(md: MarkdownIt) -> None:
    md.inline.ruler.before("link", "wiki", _wiki)
    md.inline.ruler.before("link", "hashtag", _hashtag)
    md.inline.ruler.before("emphasis", "highlight", _highlight)
    md.core.ruler.after("block", "callouts", _callouts)
    md.core.ruler.after("inline", "tasks", _tasks)
    md.core.ruler.after("inline", "anchors", _anchors)


# ———— Inside a line ————


def _wiki(state, silent: bool) -> bool:
    if not state.src.startswith("[[", state.pos):
        return False
    match = WIKI.match(state.src, state.pos, state.posMax)
    if not match:
        return False
    if not silent:
        name, heading, words = match.groups()
        target = state.env.get("targets", {}).get(key(name))
        url = target.url if target else ""
        if url and heading:
            url += "#" + slug(heading)
        token = state.push("wiki", "", 0)
        shown = words or (target.name if target else name) + (f" › {heading}" if heading else "")
        token.meta = {"name": name.strip(), "url": url, "words": shown.strip()}
    state.pos = match.end()
    return True


def _hashtag(state, silent: bool) -> bool:
    if state.src[state.pos] != "#":
        return False
    before = state.src[state.pos - 1] if state.pos else " "
    match = HASHTAG.match(state.src, state.pos, state.posMax)
    tag = tagging.clean(match.group()) if match else ""
    if not tag or not (before.isspace() or before in "([,;"):
        return False
    if not silent:
        state.push("hashtag", "", 0).meta = {"tag": tag, "words": match.group()}
    state.pos = match.end()
    return True


def _highlight(state, silent: bool) -> bool:
    start, limit = state.pos, state.posMax
    if not state.src.startswith("==", start):
        return False
    end = state.src.find("==", start + 2, limit)
    inner = state.src[start + 2 : end] if end != -1 else ""
    if not inner or inner != inner.strip():
        return False
    if not silent:
        state.push("mark_open", "mark", 1)
        state.pos, state.posMax = start + 2, end
        state.md.inline.tokenize(state)
        state.push("mark_close", "mark", -1)
    state.pos, state.posMax = end + 2, limit
    return True


# ———— Over the blocks ————


def _anchors(state) -> None:
    """An id on every heading, and the list of them."""
    for token, content in zip(state.tokens, state.tokens[1:], strict=False):
        if token.type != "heading_open":
            continue
        words = "".join(c.content or (c.meta or {}).get("words", "") for c in content.children or ()).strip()
        name, count = slug(words), 1
        while name in state.env.setdefault("slugs", set()):
            count += 1
            name = f"{slug(words)}-{count}"
        state.env["slugs"].add(name)
        token.attrSet("id", name)
        state.env.setdefault("toc", []).append((int(token.tag[1]), name, words))


def _tasks(state) -> None:
    """ "[ ] " and "[x] " at the start of a list item become checkboxes, each
    with the line it is on, which is how a click finds it in the text."""
    for item, _paragraph, content in zip(state.tokens, state.tokens[1:], state.tokens[2:], strict=False):
        if item.type != "list_item_open" or content.type != "inline" or not content.children:
            continue
        first = content.children[0]
        match = TASK.match(first.content) if first.type == "text" else None
        if match:
            first.content = first.content[match.end() :]
            box = Token("task", "", 0, meta={"done": match.group(1) != " ", "line": item.map[0]})
            content.children.insert(0, box)
            item.attrJoin("class", "task")


def _callouts(state) -> None:
    """A quotation that starts with [!NOTE] or another name is a callout."""
    out, depth = [], []
    tokens = state.tokens
    for at, token in enumerate(tokens):
        if token.type == "blockquote_open":
            title = _callout_title(tokens[at + 1 : at + 3])
            depth.append(title is not None)
            if title is not None:
                token.tag = "div"
                token.attrSet("class", f"callout callout--{title.meta['style']}")
                out += [token, title]
                continue
        elif token.type == "blockquote_close" and depth.pop():
            token.tag = "div"
        out.append(token)
    state.tokens = _without_empty(out)


def _callout_title(following) -> Token | None:
    """The title of the callout these tokens open, taken off the text."""
    if len(following) < 2 or following[1].type != "inline":
        return None
    match = CALLOUT.match(following[1].content)
    style = CALLOUTS.get(match.group(1).lower()) if match else None
    if style is None:
        return None
    following[1].content = following[1].content[match.end() :]
    title = match.group(2).strip() or match.group(1).capitalize()
    return Token("callout_title", "", 0, meta={"style": style, "title": title})


def _without_empty(tokens) -> list:
    """Drop the paragraph left with nothing once its title was taken."""
    kept, skip = [], 0
    for at, token in enumerate(tokens):
        if skip:
            skip -= 1
        elif token.type == "paragraph_open" and tokens[at + 1].content == "":
            skip = 2
        else:
            kept.append(token)
    return kept
