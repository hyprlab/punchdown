/* A table in the editor: its cells to type in, a + at its right and under it
 * for more, and at the row and the column the pointer or the cursor is in a
 * button for the rest. The keys are a spreadsheet's. */
import { atEdge, growing } from "./editor-text.js";
import { iconOf } from "./suggest.js";
import { addColumn, addRow, dropColumn, dropRow, moveColumn, moveRow, putCells } from "./tables.js";

export function button(name, label, icon) {
  const made = document.createElement("button");
  made.type = "button";
  made.className = `table-${name}`;
  made.title = label;
  made.setAttribute("aria-label", label);
  made.append(iconOf(icon));
  return made;
}

const labelOf = (row, column) => (row ? `Row ${row}, column ${column + 1}` : `Heading of column ${column + 1}`);

// What the menu of a row or a column has: words, whether it can, and what it does.
function rowItems(table, at) {
  const last = table.rows.length - 1;
  return [
    ["Add a row above", at > 0, () => addRow(table, at), at],
    ["Add a row below", true, () => addRow(table, at + 1), at + 1],
    ["Move up", at > 1, () => moveRow(table, at, at - 1), at - 1],
    ["Move down", at > 0 && at < last, () => moveRow(table, at, at + 1), at + 1],
    ["Delete row", at > 0, () => dropRow(table, at), Math.min(at, last - 1)],
  ];
}

function columnItems(table, at) {
  const last = table.aligns.length - 1;
  const align = (side) => () => { table.aligns[at] = side; };
  return [
    ["Add a column before", true, () => addColumn(table, at), at],
    ["Add a column after", true, () => addColumn(table, at + 1), at + 1],
    ["Move left", at > 0, () => moveColumn(table, at, at - 1), at - 1],
    ["Move right", at < last, () => moveColumn(table, at, at + 1), at + 1],
    ["Align left", !["", "left"].includes(table.aligns[at]), align(""), at],
    ["Align center", table.aligns[at] !== "center", align("center"), at],
    ["Align right", table.aligns[at] !== "right", align("right"), at],
    ["Delete column", last > 0, () => dropColumn(table, at), Math.min(at, last - 1)],
  ];
}

export class TableView {
  // changed(): after a change to its shape. leave(way): the cursor goes on before (-1) or after it (1). remove(): all of it.
  constructor(table, { menu, changed, leave, remove }) {
    Object.assign(this, { table, changed, leave, remove, at: [0, 0] });
    this.el = document.createElement("div");
    this.el.className = "editor-table";
    this.scroller = document.createElement("div");
    this.scroller.className = "editor-table-scroll";
    this.grid = document.createElement("table");
    this.scroller.append(this.grid);
    const [wider, longer] = [button("add table-add--column", "Add a column", "plus"), button("add table-add--row", "Add a row", "plus")];
    this.handles = [button("handle table-handle--row", "Row", "dots"), button("handle table-handle--column", "Column", "dots")];
    this.handles.forEach((handle) => handle.setAttribute("popovertarget", menu));
    this.el.append(this.scroller, wider, longer, ...this.handles);
    wider.addEventListener("click", () => this.shape(() => addColumn(table, table.aligns.length), 0, table.aligns.length));
    longer.addEventListener("click", () => this.shape(() => addRow(table, table.rows.length), table.rows.length, 0));
    for (const type of ["pointerover", "focusin"]) this.grid.addEventListener(type, (event) => this.point(event.target.closest("th, td")));
    // Under the text of a cell that is lower than its row.
    this.grid.addEventListener("click", ({ target }) => { if (target.matches("th, td")) this.focus(...this.placeOf(target)); });
    this.scroller.addEventListener("scroll", () => this.point(this.cell(...this.at).closest("th, td")));
    this.draw();
  }

  draw() {
    this.grid.replaceChildren(...this.table.rows.map((cells, row) => {
      const line = document.createElement("tr");
      line.append(...cells.map((text, column) => {
        const cell = document.createElement(row ? "td" : "th");
        cell.style.textAlign = this.table.aligns[column];
        cell.append(growing(text, labelOf(row, column)));
        return cell;
      }));
      return line;
    }));
  }

  cell(row, column) { return this.grid.rows[row].cells[column].querySelector("textarea"); }

  placeOf(area) {
    const cell = area.closest("th, td");
    return [cell.parentElement.rowIndex, cell.cellIndex];
  }

  typed(area) {
    const [row, column] = this.placeOf(area);
    this.table.rows[row][column] = area.value;
    this.table.source = null;
  }

  // The buttons go to the row and the column of a cell.
  point(cell) {
    if (!cell) return;
    this.at = [cell.parentElement.rowIndex, cell.cellIndex];
    const [box, all, seen] = [cell, this.el, this.scroller].map((one) => one.getBoundingClientRect());
    const [row, column] = this.handles;
    row.style.top = `${box.top - all.top + box.height / 2}px`;
    const middle = Math.min(Math.max(box.left + box.width / 2, seen.left), seen.right);
    column.style.left = `${middle - all.left}px`;
  }

  items(handle) {
    const [row, column] = this.at;
    const ofRow = handle === this.handles[0];
    const items = ofRow ? rowItems(this.table, row) : columnItems(this.table, column);
    const done = items.filter(([, can]) => can)
      .map(([words, , change, to]) => [words, () => this.shape(change, ...(ofRow ? [to, column] : [row, to]))]);
    return [...done, ["Delete table", this.remove]];
  }

  // A change to its rows or columns, and the cell the cursor is in after it.
  shape(change, row, column) {
    change();
    this.table.source = null;
    this.draw();
    this.focus(row, column);
    this.changed();
  }

  focus(row, column, end = true) {
    const area = this.cell(row, column);
    area.focus();
    area.setSelectionRange(...(end ? [area.value.length, area.value.length] : [0, 0]));
    this.point(area.closest("th, td"));
  }

  // The cell so many further on, over the ends of the rows.
  step(row, column, by) {
    const width = this.table.aligns.length;
    const to = row * width + column + by;
    if (to < 0) return this.leave(-1);
    if (to >= this.table.rows.length * width) return this.leave(1);
    return this.focus(Math.floor(to / width), to % width, by < 0);
  }

  // Enter goes down, and on from the last row to a new one; from an empty last row it goes out, as in a list.
  down(row, column) {
    const { rows } = this.table;
    if (row < rows.length - 1) { this.focus(row + 1, column); return; }
    if (row < 2 || rows[row].some((cell) => cell.trim())) { this.shape(() => addRow(this.table, row + 1), row + 1, 0); return; }
    dropRow(this.table, row);
    this.table.source = null;
    this.draw();
    this.leave(1);
    this.changed();
  }

  tab(row, column, back) {
    const last = row === this.table.rows.length - 1 && column === this.table.aligns.length - 1;
    if (last && !back) this.shape(() => addRow(this.table, row + 1), row + 1, 0);
    else this.step(row, column, back ? -1 : 1);
  }

  // Up or down a row in a column, or out.
  across(row, column, way) {
    if (this.table.rows[row + way]) this.focus(row + way, column);
    else this.leave(way);
  }

  // True when the key was the table's to handle.
  key(area, event) {
    const [row, column] = this.placeOf(area);
    const empty = () => !this.table.rows.flat().some((cell) => cell.trim());
    const [can, go] = {
      Tab: [() => true, () => this.tab(row, column, event.shiftKey)],
      Enter: [() => true, () => this.down(row, column)],
      ArrowDown: [() => atEdge(area, 1), () => this.across(row, column, 1)],
      ArrowUp: [() => atEdge(area, -1), () => this.across(row, column, -1)],
      ArrowRight: [() => area.selectionStart === area.value.length, () => this.step(row, column, 1)],
      ArrowLeft: [() => area.selectionEnd === 0, () => this.step(row, column, -1)],
      Backspace: [empty, () => this.remove()],
    }[event.key] || [];
    if (!can?.() || (event.shiftKey && event.key !== "Tab")) return false;
    event.preventDefault();
    go();
    return true;
  }

  // Cells copied from a spreadsheet fill the ones from here on.
  paste(area, event) {
    const text = event.clipboardData.getData("text/plain");
    if (!text.includes("\t")) return false;
    event.preventDefault();
    const [row, column] = this.placeOf(area);
    this.shape(() => putCells(this.table, text, row, column), row, column);
    return true;
  }
}
