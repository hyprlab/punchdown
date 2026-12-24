/* Writing Markdown in a textarea: the toolbar, the usual keys, lists that go
 * on by themselves, [[ and # with suggestions, and files pasted or dropped. */
import { toastError } from "../ui/js/toast.js";
import { caretBox, insert, lineAt, replace, wrap } from "./editor-text.js";
import { sendFile } from "./files.js";
import { endSuggest, lookUp, suggest, suggestKey } from "./suggest.js";

const WRAPS = { bold: "**", italic: "*", code: "`" };
const PREFIXES = { heading: "## ", list: "- ", numbered: "1. ", tasks: "- [ ] ", quote: "> [!NOTE]\n> " };
const TABLE = "| Name | Value |\n| --- | --- |\n|  |  |\n";
const KEYS = { b: "bold", i: "italic", e: "code" };

function useTool(area, name, pickFile) {
  area.focus();
  if (WRAPS[name]) wrap(area, WRAPS[name]);
  else if (PREFIXES[name]) prefix(area, PREFIXES[name]);
  else if (name === "table") insert(area, `${lineAt(area).before ? "\n\n" : ""}${TABLE}`);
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

function onKey(area, event) {
  if (suggestKey(event)) return;
  const tool = (event.ctrlKey || event.metaKey) && KEYS[event.key.toLowerCase()];
  if (tool) {
    event.preventDefault();
    wrap(area, WRAPS[tool]);
  } else if (event.key === "Enter" && !event.shiftKey && !event.ctrlKey && !event.metaKey) {
    continueList(area, event);
  } else if (event.key === "Tab") {
    indent(area, event);
  }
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

async function addFiles(area, files) {
  for (const file of files) {
    try {
      const { markdown } = await sendFile("/files", file);
      insert(area, `${lineAt(area).before ? "\n" : ""}${markdown}\n`);
    } catch (err) {
      toastError(err);
    }
  }
}

export function setUpEditor(area) {
  const box = area.closest(".editor") || area;
  const chooser = box.querySelector?.("input[type=file]");
  area.addEventListener("keydown", (event) => onKey(area, event));
  area.addEventListener("input", () => offer(area));
  area.addEventListener("blur", endSuggest);
  area.addEventListener("scroll", endSuggest);
  area.addEventListener("paste", (event) => {
    if (!event.clipboardData.files.length) return;
    event.preventDefault();
    addFiles(area, [...event.clipboardData.files]);
  });
  area.addEventListener("dragover", (event) => {
    if ([...event.dataTransfer.types].includes("Files")) { event.preventDefault(); box.classList.add("is-dropping"); }
  });
  area.addEventListener("dragleave", () => box.classList.remove("is-dropping"));
  area.addEventListener("drop", (event) => {
    box.classList.remove("is-dropping");
    if (!event.dataTransfer.files.length) return;
    event.preventDefault();
    addFiles(area, [...event.dataTransfer.files]);
  });
  chooser?.addEventListener("change", () => { addFiles(area, [...chooser.files]); chooser.value = ""; });
  box.querySelectorAll?.("[data-tool]").forEach((button) => {
    button.addEventListener("click", () => useTool(area, button.dataset.tool, () => chooser.click()));
  });
}
