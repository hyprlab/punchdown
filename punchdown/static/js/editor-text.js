/* Changing a textarea's text the way typing does, so the browser's own undo
 * takes it back, and finding where in the window the cursor is. */

export function replace(area, from, to, text) {
  area.focus();
  area.setSelectionRange(from, to);
  // Deprecated and without a replacement: nothing else keeps the undo history.
  const typed = text ? document.execCommand("insertText", false, text) : from === to || document.execCommand("delete");
  if (typed) return;
  area.setRangeText(text, from, to, "end");
  area.dispatchEvent(new Event("input", { bubbles: true }));
}

export function insert(area, text) {
  replace(area, area.selectionStart, area.selectionEnd, text);
}

// Around the selection, or off it when it is there already.
export function wrap(area, mark) {
  const { selectionStart: from, selectionEnd: to, value } = area;
  const n = mark.length;
  if (value.slice(from - n, from) === mark && value.slice(to, to + n) === mark) {
    const inner = value.slice(from, to);
    replace(area, from - n, to + n, inner);
    area.setSelectionRange(from - n, to - n);
    return;
  }
  replace(area, from, to, mark + value.slice(from, to) + mark);
  area.setSelectionRange(from + n, to + n);
}

// The line the cursor is on: where it starts, all of it, and up to the cursor.
export function lineAt(area) {
  const { value, selectionStart: at } = area;
  const start = value.lastIndexOf("\n", at - 1) + 1;
  const end = value.indexOf("\n", at);
  return { start, line: value.slice(start, end === -1 ? undefined : end), before: value.slice(start, at) };
}

// A field as tall as its text (panel.css): a copy of the text beside it, out of sight, makes the room.
export function growing(text, label) {
  const el = document.createElement("div");
  const area = document.createElement("textarea");
  el.className = "grow";
  el.dataset.text = text;
  Object.assign(area, { rows: 1, value: text });
  area.setAttribute("aria-label", label);
  area.addEventListener("input", () => { el.dataset.text = area.value; });
  el.append(area);
  return el;
}

// Whether the cursor is on the first line as drawn (-1) or the last (1).
export function atEdge(area, way) {
  const { value, selectionStart: from, selectionEnd: to } = area;
  if (from !== to) return false;
  const rest = way > 0 ? value.slice(to) : value.slice(0, from);
  if (!rest || rest.includes("\n")) return !rest;
  return caretBox(area, from).top === caretBox(area, way > 0 ? value.length : 0).top;
}

const COPIED = ["fontFamily", "fontSize", "fontWeight", "lineHeight", "letterSpacing", "paddingTop", "paddingRight", "paddingBottom",
  "paddingLeft", "borderTopWidth", "borderLeftWidth", "tabSize"];

// A textarea doesn't say where its text is drawn, so the text up to the
// position is laid out again in a box of the same measures.
export function caretBox(area, position) {
  const style = getComputedStyle(area);
  const mirror = document.createElement("div");
  COPIED.forEach((name) => { mirror.style[name] = style[name]; });
  Object.assign(mirror.style, { position: "absolute", visibility: "hidden", top: "0", left: "0", boxSizing: "border-box", width: `${area.clientWidth}px`, whiteSpace: "pre-wrap", overflowWrap: "break-word" });
  mirror.textContent = area.value.slice(0, position);
  const mark = document.createElement("span");
  mark.textContent = "\u200b";
  mirror.append(mark);
  document.body.append(mirror);
  const box = area.getBoundingClientRect();
  const top = box.top + mark.offsetTop - area.scrollTop;
  const left = box.left + mark.offsetLeft;
  const height = mark.offsetHeight;
  mirror.remove();
  return { left, top, bottom: top + height };
}
