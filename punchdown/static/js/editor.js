/* Writing Markdown in a textarea: the toolbar, the usual keys, lists that go
 * on by themselves, [[ and # with suggestions, and files pasted or dropped. */
import { toastError } from "../ui/js/toast.js";
import { selectsAll } from "./editor-all.js";
import { Flow } from "./editor-flow.js";
import { caretBox, insert, lineAt, replace, wrap } from "./editor-text.js";
import { sendFile } from "./files.js";
import { endSuggest, lookUp, suggest, suggestKey } from "./suggest.js";
import { writeTable } from "./tables.js";

const WRAPS = { bold: "**", italic: "*", code: "`" };
const PREFIXES = { heading: "## ", list: "- ", numbered: "1. ", tasks: "- [ ] ", quote: "> [!NOTE]\n> " };
const KEYS = { b: "bold", i: "italic", e: "code" };

function useTool(area, name, pickFile) {
  area.focus();
  if (WRAPS[name]) wrap(area, WRAPS[name]);
  else if (PREFIXES[name]) prefix(area, PREFIXES[name]);
  else if (name === "link") insert(area, "[[");
  else if (name === "image") pickFile();
}

function prefix(area, text) {
  const { start, line } = lineAt(area);
  if (line.startsWith(text)) replace(area, start, start + text.length, "");
  else replace(area, start, start, text);
}

// Enter in a list starts its next item; in an empty item it ends the list.
function continueList(area, event) {
  const { start, before } = lineAt(area);
  const item = before.match(/^(\s*)(?:([-*+])(\s+\[[ xX]\])?|(\d+)([.)])|(>))\s+/);
  if (!item || area.selectionStart !== area.selectionEnd) return;
  event.preventDefault();
  if (before.length === item[0].length) {
    replace(area, start, area.selectionStart, "");
    return;
  }
  const [, indent, bullet, box, number, dot] = item;
  const next = bullet ? `${bullet} ${box ? "[ ] " : ""}` : number ? `${Number(number) + 1}${dot} ` : "> ";
  insert(area, `\n${indent}${next}`);
}

function indent(area, event) {
  const { start, line } = lineAt(area);
  if (!/^\s*([-*+]|\d+[.)])\s/.test(line)) return; // Tab leaves the field, as everywhere
  event.preventDefault();
  if (event.shiftKey) replace(area, start, start + line.match(/^ {0,2}/)[0].length, "");
  else replace(area, start, start, "  ");
}

function onKey(area, event, flow) {
  if (suggestKey(event)) return;
  const tool = (event.ctrlKey || event.metaKey) && KEYS[event.key.toLowerCase()];
  if (tool) {
    event.preventDefault();
    wrap(area, WRAPS[tool]);
  } else if (!flow?.key(area, event) && !flow?.viewOf(area)) {
    // In a table Enter and Tab are the table's.
    writeOn(area, event);
  }
}

function writeOn(area, event) {
  if (event.key === "Tab") indent(area, event);
  else if (event.key === "Enter" && !event.shiftKey && !event.ctrlKey && !event.metaKey) continueList(area, event);
}

// What is being typed after [[ or #, up to the cursor.
function asked(area) {
  const { before } = lineAt(area);
  const link = before.match(/\[\[([^[\]|#]*)$/);
  if (link) return { source: "link", text: link[1], from: area.selectionStart - link[0].length };
  const tag = before.match(/(?:^|[\s([])#([\p{L}\d_][\p{L}\d_/-]*)$/u);
  return tag ? { source: "tag", text: tag[1], from: area.selectionStart - tag[1].length - 1 } : null;
}

async function offer(area) {
  const wanted = asked(area);
  if (!wanted) { endSuggest(); return; }
  const at = area.selectionStart;
  const found = await lookUp(wanted.source, wanted.text);
  if (area.selectionStart !== at || document.activeElement !== area) return;
  // The tag as typed is no suggestion.
  const items = found.filter((item) => item.value !== wanted.text);
  suggest(items, caretBox(area, wanted.from), (item) => {
    const closed = area.value.slice(area.selectionStart).startsWith("]]") ? 2 : 0;
    const text = wanted.source === "tag" ? `#${item.value} ` : item.value;
    replace(area, wanted.from, area.selectionStart + (wanted.source === "link" ? closed : 0), text);
  });
}

// current(): the field to write in once a file is there, which may be another by then.
async function addFiles(current, files) {
  for (const file of files) {
    try {
      const { markdown } = await sendFile("/files", file);
      const area = current();
      const inCell = Boolean(area.closest("table"));
      insert(area, inCell ? markdown : `${lineAt(area).before ? "\n" : ""}${markdown}\n`);
    } catch (err) {
      toastError(err);
    }
  }
}

// Cells copied from a spreadsheet, as a table; null for anything else.
function copiedCells(data) {
  const text = data.getData("text/plain").replace(/\r?\n$/, "");
  if (!text.includes("\t") || !data.getData("text/html").includes("<table")) return null;
  const rows = text.split(/\r?\n/).map((line) => line.split("\t"));
  const width = Math.max(...rows.map((row) => row.length));
  return writeTable({ rows: rows.map((row) => Array.from({ length: width }, (_, at) => row[at] ?? "")), aligns: Array(width).fill("") });
}

function onPaste(event, current, flow) {
  const { files } = event.clipboardData;
  const view = flow?.viewOf(event.target);
  const cells = flow && !view && copiedCells(event.clipboardData);
  if (view?.paste(event.target, event)) return;
  if (!cells && !files.length) return;
  event.preventDefault();
  if (cells) flow.insertTable(cells); // a spreadsheet puts a picture of them there too
  else addFiles(current, [...files]);
}

// What any field that takes Markdown has, whether it is one field (root) or several in it.
function listen(root, current, flow) {
  const box = root.closest(".editor") || root;
  root.addEventListener("keydown", (event) => { if (event.target.matches("textarea")) onKey(event.target, event, flow); });
  root.addEventListener("input", (event) => { flow?.typed(event.target, event); offer(current()); });
  root.addEventListener("focusout", endSuggest);
  root.addEventListener("scroll", endSuggest);
  root.addEventListener("paste", (event) => onPaste(event, current, flow));
  root.addEventListener("dragover", (event) => {
    if ([...event.dataTransfer.types].includes("Files")) { event.preventDefault(); box.classList.add("is-dropping"); }
  });
  root.addEventListener("dragleave", () => box.classList.remove("is-dropping"));
  root.addEventListener("drop", (event) => {
    box.classList.remove("is-dropping");
    if (!event.dataTransfer.files.length) return;
    event.preventDefault();
    addFiles(current, [...event.dataTransfer.files]);
  });
}

// A field for Markdown as it is typed, with no toolbar.
export const setUpEditor = (area) => listen(area, () => area);

// The text of a document: its field gives way to one that has tables in it.
export function setUpDocument(area) {
  const box = area.closest(".editor");
  const store = Object.assign(document.createElement("input"), { type: "hidden", name: area.name, value: area.value });
  store.placeholder = area.placeholder;
  const flow = new Flow(store, () => store.dispatchEvent(new Event("input", { bubbles: true })));
  area.replaceWith(store, flow.el, flow.menu);
  flow.shareMenu();
  selectsAll(flow);
  const current = () => flow.field();
  listen(flow.el, current, flow);
  flow.el.addEventListener("beforeinput", (event) => {
    const way = { historyUndo: -1, historyRedo: 1 }[event.inputType];
    if (way) { event.preventDefault(); flow.undo(way); }
  });
  const chooser = box.querySelector("input[type=file]");
  chooser.addEventListener("change", () => { addFiles(current, [...chooser.files]); chooser.value = ""; });
  const buttons = [...box.querySelectorAll("[data-tool]")];
  for (const button of buttons) {
    const { tool } = button.dataset;
    button.addEventListener("click", () => (tool === "table" ? flow.insertTable() : useTool(current(), tool, () => chooser.click())));
  }
  // A cell is one line of text: no heading, list or table goes in it.
  flow.el.addEventListener("focusin", ({ target }) => {
    const inTable = Boolean(flow.viewOf(target));
    for (const button of buttons) button.disabled = inTable && (button.dataset.tool in PREFIXES || button.dataset.tool === "table");
  });
  return flow;
}
