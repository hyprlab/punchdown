/* The text of a document, or of notes, as it is written: Markdown in one or more text
 * fields, and between them its tables, drawn as tables (editor-table.js) or,
 * for those a person switched over, in Markdown too.
 * All of it together is Markdown in the form's own field, kept up to date. */
import { History } from "./editor-history.js";
import { TableView, button } from "./editor-table.js";
import { atEdge, growing } from "./editor-text.js";
import { shareAmong } from "./shared-popover.js";
import { EMPTY, addRow, partsOf, writeTable } from "./tables.js";

const MENU = "table-menu";

// The text beside a table, without the blank line that sets the two apart.
function textBlock(raw, afterTable, beforeTable, label) {
  const before = (afterTable && raw.match(/^\n([ \t]*\n)?/)?.[0]) || "";
  const after = (beforeTable && raw.slice(before.length).match(/(\n[ \t]*)?\n$/)?.[0]) || "";
  const first = raw.slice(before.length, raw.length - after.length);
  const el = growing(first, label);
  const area = el.firstElementChild;
  const gap = (kept) => (kept.length > 1 ? kept : "\n\n");
  const source = () => {
    if (area.value === first) return raw;
    if (!area.value) return afterTable ? (beforeTable ? "\n\n" : "\n") : "";
    return (afterTable ? gap(before) : "") + area.value + (beforeTable ? after || "\n\n" : "");
  };
  return { el, area, source, hidden: before.length };
}

export class Flow {
  constructor(store, announce) {
    Object.assign(this, { store, announce });
    this.el = document.createElement("div");
    this.el.className = "editor-flow";
    this.written = new Set(); // which of its tables are shown in Markdown: the first is 0
    this.menu = document.createElement("div");
    Object.assign(this.menu, { className: "popover table-menu", id: MENU, popover: "auto" });
    this.draw(store.value);
    this.history = new History(store.value, { block: 0, from: 0, to: 0 });
    this.el.addEventListener("focusin", ({ target }) => { if (target.matches("textarea")) this.last = target; });
    this.el.addEventListener("click", ({ target }) => { if (target === this.el) this.enter(this.blocks.length - 1, 1); });
  }

  // Once both are in the page.
  shareMenu() {
    shareAmong(this.el, this.menu, (handle) => {
      const { view } = this.blocks.find(({ el }) => el.contains(handle));
      this.menu.replaceChildren(...view.items(handle).map(([words, act]) => {
        const item = document.createElement("button");
        Object.assign(item, { type: "button", className: "pick", textContent: words });
        item.addEventListener("click", () => { this.menu.hidePopover(); act(); });
        return item;
      }));
    });
  }

  value() { return this.blocks.map((block) => block.source()).join(""); }

  // The field the cursor is in, or was in last.
  field() { return this.last?.isConnected ? this.last : this.blocks.at(-1).area; }

  blockOf(area) { return this.blocks.findIndex(({ el }) => el.contains(area)); }

  viewOf(area) { return this.blocks[this.blockOf(area)]?.view; }

  inTable(area) {
    const { view, written } = this.blocks[this.blockOf(area)] || {};
    return Boolean(view || written);
  }

  tableBlock(table, at) {
    const view = new TableView(table, {
      menu: MENU,
      changed: () => this.changed(),
      leave: (way) => this.enter(at + way, -way),
      remove: () => this.removeTable(at),
    });
    view.el.append(this.toggle(at, "Show as Markdown", "code"));
    return { el: view.el, view, source: () => table.source ?? writeTable(table) };
  }

  // The same table as its Markdown, to type in like the text around it.
  writtenBlock(table, at) {
    const el = growing(table.source ?? writeTable(table), "Table in Markdown");
    const area = el.firstElementChild;
    const box = document.createElement("div");
    box.className = "editor-table is-written";
    box.append(el, this.toggle(at, "Show as a table", "table"));
    return { el: box, area, written: true, source: () => area.value };
  }

  toggle(at, label, icon) {
    const made = button("toggle", label, icon);
    made.addEventListener("click", () => this.switchOver(at));
    return made;
  }

  // From a table to its Markdown, or back. What is no table any more joins the text.
  switchOver(at) {
    const nth = (at - 1) / 2;
    const before = this.blocks.length;
    if (!this.written.delete(nth)) this.written.add(nth);
    this.draw(this.value());
    this.shiftWritten(nth + 1, (this.blocks.length - before) / 2);
    this.enter(Math.min(at, this.blocks.length - 1));
    this.changed();
  }

  // Tables came (or went) before the ones from this on.
  shiftWritten(from, by) { this.written = new Set([...this.written].map((nth) => (nth < from ? nth : nth + by))); }

  draw(text) {
    const scrolled = this.el.scrollTop;
    const parts = partsOf(text);
    this.blocks = parts.map((part, at) => (typeof part === "string" ? textBlock(part, at > 0, at < parts.length - 1, this.store.label)
      : this.written.has((at - 1) / 2) ? this.writtenBlock(part, at) : this.tableBlock(part, at)));
    if (parts.length === 1) this.blocks[0].area.placeholder = this.store.placeholder;
    this.el.replaceChildren(...this.blocks.map(({ el }) => el));
    this.el.scrollTop = scrolled;
  }

  // Into a block, at its start (-1) or its end (1).
  enter(at, end = -1) {
    const { area, view } = this.blocks[at];
    if (view) { view.focus(end < 0 ? 0 : view.table.rows.length - 1, end < 0 ? 0 : view.table.aligns.length - 1, end > 0); return; }
    area.focus();
    const to = end < 0 ? 0 : area.value.length;
    area.setSelectionRange(to, to);
  }

  place() {
    const area = this.field();
    const block = Math.max(0, this.blockOf(area));
    const { selectionStart: from, selectionEnd: to } = area;
    return { block, cell: this.blocks[block].view?.placeOf(area), from, to, written: [...this.written] };
  }

  goTo({ block, cell, from, to }) {
    const { area, view } = this.blocks[block];
    const field = view ? view.cell(...(cell || [0, 0])) : area;
    field.focus();
    field.setSelectionRange(from, to);
  }

  // Everything new at once: a starter, a step back.
  write(text, place = { block: 0, from: 0, to: 0 }) {
    this.written.clear();
    this.draw(text);
    this.goTo(place);
    this.changed();
  }

  changed(kind = null) {
    this.store.value = this.value();
    this.history.add(this.store.value, this.place(), kind);
    if (!kind) this.announce();
  }

  undo(by) {
    const step = this.history.move(by);
    if (!step) return;
    this.written = new Set(step.place.written);
    this.draw(step.value);
    this.goTo(step.place);
    this.store.value = step.value;
    this.announce();
  }

  // Typed in one of the fields. A table written out in the text becomes one once the cursor is past it.
  typed(area, { inputType, data }) {
    const { view, written } = this.blocks[this.blockOf(area)];
    if (view) view.typed(area);
    else if (!written && this.split(area, inputType === "insertFromPaste")) return;
    this.changed(data?.length > 1 ? "written" + this.history.at : `${inputType} ${this.blockOf(area)}`);
  }

  split(area, pasted) {
    const parts = partsOf(area.value);
    if (parts.length === 1) return false;
    const [block, caret] = [this.blockOf(area), area.selectionStart];
    const { at, from } = partAt(parts, caret, pasted);
    if (typeof parts[at] !== "string") return false;
    this.shiftWritten(block / 2, (parts.length - 1) / 2);
    this.draw(this.value());
    // Its heading was just written: on to its first row.
    if (at && caret === from + 1 && parts[at - 1].rows.length === 1) {
      const { view } = this.blocks[block + at - 1];
      view.shape(() => addRow(view.table, 1), 1, 0);
      return true;
    }
    const { area: field, hidden } = this.blocks[block + at];
    const to = Math.max(0, caret - from - (at ? hidden : 0));
    field.focus();
    field.setSelectionRange(to, to);
    this.changed();
    return true;
  }

  // At the cursor, on lines of its own.
  insertTable(source = EMPTY) {
    const area = this.field();
    const block = this.blockOf(area);
    if (this.inTable(area)) return;
    const { value, selectionStart: from, selectionEnd: to } = area;
    const [before, after] = [value.slice(0, from).trimEnd(), value.slice(to).trimStart()];
    const nth = partsOf(before).length;
    this.shiftWritten(block / 2, 1);
    area.value = [before, source, after].filter(Boolean).join("\n\n");
    this.draw(this.value());
    this.goTo({ block: block + nth, cell: [0, 0], from: 0, to: 0 });
    this.changed();
  }

  removeTable(at) {
    const [before, after] = [this.blocks[at - 1].area.value.trimEnd(), this.blocks[at + 1].area.value];
    const text = [before, after].filter(Boolean).join("\n\n");
    const around = (from, to) => this.blocks.slice(from, to).map((block) => block.source()).join("");
    const [first, last] = [around(0, at - 1), around(at + 2)];
    this.shiftWritten((at + 1) / 2, -1);
    this.draw([first && `${first}\n\n`, text, last && `\n\n${last}`].filter(Boolean).join(""));
    this.goTo({ block: at - 1, from: before.length, to: before.length });
    this.changed();
  }

  // True when the key took the cursor from the text into the table beside it, or took a step back.
  key(area, event) {
    const { key, shiftKey: shift } = event;
    if (event.ctrlKey || event.metaKey) {
      const way = { z: shift ? 1 : -1, y: 1 }[key.toLowerCase()];
      if (way) { event.preventDefault(); this.undo(way); }
      return Boolean(way);
    }
    const at = this.blockOf(area);
    if (this.blocks[at].view) return this.blocks[at].view.key(area, event);
    const way = shift ? 0 : wayOut(area, key);
    if (!way || !this.blocks[at + way]) return false;
    event.preventDefault();
    this.enter(at + way, -way);
    return true;
  }
}

// The part of a text the cursor is in, and where that starts. At the end of a table it is still in it, unless it was pasted.
function partAt(parts, caret, pasted) {
  let from = 0;
  for (const [at, part] of parts.entries()) {
    const end = from + (part.source ?? part).length;
    if (caret < end || (caret === end && !(part.source && pasted))) return { at, from };
    from = end;
  }
  return { at: parts.length - 1, from };
}

// Which block a key goes to from here: the one after (1), the one before (-1) or none.
function wayOut(area, key) {
  if (area.selectionStart !== area.selectionEnd) return 0;
  if (["ArrowRight", "Delete"].includes(key)) return area.selectionEnd === area.value.length ? 1 : 0;
  if (["ArrowLeft", "Backspace"].includes(key)) return area.selectionStart === 0 ? -1 : 0;
  const way = { ArrowDown: 1, ArrowUp: -1 }[key];
  return way && atEdge(area, way) ? way : 0;
}
