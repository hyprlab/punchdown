/* What the steps of importing a spreadsheet show (csv-import.js), drawn from
 * the server's answers. Everything from the file is set as text. */
export const byId = (id) => document.getElementById(id);

export function el(tag, props = {}, ...children) {
  const made = Object.assign(document.createElement(tag), props);
  made.append(...children);
  return made;
}

const options = (rows) => rows.map(({ value, label }) => new Option(label, value));
const grouped = (groups) => groups.map((group) => {
  const made = el("optgroup", { label: group.label });
  made.append(...options(group.options));
  return made;
});
export const plural = (count, one, many = `${one}s`) => `${count.toLocaleString()} ${count === 1 ? one : many}`;

// ———— The columns ————

const OWN = "extra", SKIP = "skip";

export function drawColumns(found) {
  const kind = byId("csv-kind");
  kind.replaceChildren(new Option("Choose…", ""), ...grouped(found.kinds));
  kind.value = found.kind;
  byId("csv-headed").checked = found.headed;
  byId("csv-dates").hidden = !found.dates;
  byId("csv-columns").replaceChildren(...found.columns.flatMap((column, at) => (column.empty ? [] : [columnRow(column, at, found)])));
  drawMatched(found);
}

function columnRow(column, at, found) {
  const select = el("select", { className: "select" });
  select.dataset.column = at;
  select.setAttribute("aria-label", `${column.name} goes into`);
  const rest = found.kind === "document" ? [] : [{ value: OWN, label: "A field of its own" }];
  select.append(...options([...rest, { value: SKIP, label: "Leave it out" }]), ...grouped(found.groups));
  select.value = column.target;
  const row = el("li", { className: "csv-column" }, el("div", {}, el("strong", { textContent: column.name }), el("small")), select);
  drawChosen(row, column);
  return row;
}

export function drawChosen(row, { target, secret, samples }) {
  row.dataset.target = target;
  row.querySelector("small").textContent = secret || target === "password" ? "Hidden, as these look like passwords" : samples.join(", ");
}

// Said again after each change.
export function drawMatched({ columns, rows }) {
  const used = columns.filter((column) => !column.empty);
  const own = used.filter((column) => column.target === OWN).length;
  const left = used.filter((column) => column.target === SKIP).length;
  const parts = [`${used.length - own - left} of ${plural(used.length, "column")} matched`];
  if (own) parts.push(`${own} kept as ${own === 1 ? "a field of its own" : "fields of their own"}`);
  if (left) parts.push(`${left} left out`);
  byId("csv-matched").textContent = `${plural(rows, "row")}. ${parts.join(", ")}.`;
  byId("csv-leave").hidden = !own;
  // A column that says it leaves nothing to choose for all of them.
  byId("csv-kind").closest(".field").hidden = columns.some((column) => column.target === "kind");
}

// ———— The words no list knows ————

export function drawValues(asks) {
  byId("csv-values").replaceChildren(...asks.map((ask) => el("fieldset", { className: "csv-ask" },
    el("legend", { className: "rail-title", textContent: ask.name === ask.field ? ask.name : `${ask.name}, as ${ask.field}` }),
    ...ask.values.map(({ text, count, answer }) => {
      const select = el("select", { className: "select" }, ...options(ask.options));
      select.value = answer;
      select.dataset.column = ask.column;
      select.dataset.text = text;
      const words = el("span", {}, el("strong", { textContent: text || "Nothing" }), el("small", { textContent: plural(count, "row") }));
      return el("label", { className: "csv-column" }, words, select);
    }))));
}

export function answersGiven() {
  const answers = {};
  for (const { dataset, value } of byId("csv-values").querySelectorAll("select")) {
    (answers[dataset.column] ??= {})[dataset.text] = value;
  }
  return answers;
}

// ———— What it brings ————

const STATES = { new: "New", changed: "Updated", same: "Here already" };

export function factRow({ what, count }) {
  return el("div", { className: "fact" }, el("dt", { textContent: what }), el("dd", { textContent: count }));
}

function summary({ saved, total, changed, already }) {
  const parts = [];
  if (total) parts.push(`${saved ? "Added" : "This adds"} ${plural(total, "record")}.`);
  if (changed) parts.push(`${saved ? "Updated" : "It updates"} ${changed.toLocaleString()} that ${changed === 1 ? "was" : "were"} here already.`);
  if (already) parts.push(`${plural(already, "row")} ${already === 1 ? "is" : "are"} here already and ${already === 1 ? "stays" : "stay"} as ${already === 1 ? "it is" : "they are"}.`);
  return parts.join(" ") || "There is nothing to import in this file.";
}

export const more = (count) => (count ? [el("li", { className: "hint", textContent: `And ${count.toLocaleString()} more.` })] : []);

export function drawCheck(report) {
  byId("csv-sum").textContent = summary(report);
  const same = byId("csv-same");
  same.hidden = !report.matches;
  same.querySelector(".field-label").textContent = `${plural(report.matches, "row")} ${report.matches === 1 ? "has the name of something" : "have the names of things"} here already`;
  byId("csv-made").replaceChildren(...report.made.map(factRow));
  const notes = byId("csv-notes");
  notes.hidden = !report.notes.length;
  notes.querySelector("ul").replaceChildren(...report.notes.map((note) => el("li", {},
    el("strong", { textContent: note.name ? `Row ${note.row}, ${note.name}: ` : `Row ${note.row}: ` }), note.text)), ...more(report.more_notes));
  const rows = byId("csv-rows");
  rows.hidden = !report.rows.length;
  rows.querySelector("ul").replaceChildren(...report.rows.map((row) => {
    const state = el("span", { className: "csv-state", textContent: STATES[row.state] });
    state.dataset.state = row.state;
    return el("li", { className: "manage-item" }, el("div", { className: "manage-meta" },
      el("span", { className: "manage-title", textContent: row.name }),
      el("span", { className: "manage-sub", textContent: [row.kind, row.says].filter(Boolean).join(" · ") })), state);
  }), ...more(report.more_rows));
}

export function drawDone(report) {
  byId("csv-done").textContent = summary(report);
  byId("csv-undo").hidden = !report.total;
  const see = byId("csv-see");
  see.href = report.url;
  see.hidden = !report.total;
}
