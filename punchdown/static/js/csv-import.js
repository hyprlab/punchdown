/* Settings > Import, a spreadsheet: a panel over the settings window that goes
 * from the file to the records. The server reads the file at each step and
 * keeps nothing, so the browser holds it and what was chosen (plan). */
import { api } from "../ui/js/api.js";
import { reloadWith, toastError } from "../ui/js/toast.js";
import { answersGiven, byId, drawCheck, drawChosen, drawColumns, drawDone, drawMatched, drawValues } from "./csv-draw.js";
import { sendFile } from "./files.js";
import { Stepper } from "./steps.js";

const opener = byId("csv-open");
let wizard = null, file = null, plan = {}, found = null, report = null;
// The columns the person chose for, which a new guess leaves alone.
let chosen = new Set();
let asked = 0;

// ———— Steps ————

const dayFirst = () => new Intl.DateTimeFormat().formatToParts(new Date()).find(({ type }) => type === "day" || type === "month")?.type === "day";

// The button says how many records it makes, so there is none for nothing.
function next(step) {
  if (step !== "check") return { label: "Next" };
  const adds = report ? report.total + report.changed : 0;
  return { label: adds ? `Import ${adds.toLocaleString()}` : "Import", busy: "Importing…", ready: adds > 0 };
}

const busily = (work) => wizard.busily(work);
const ask = (address, more = {}) => sendFile(address, file, { plan: JSON.stringify(plan), ...more });

// ———— The file and its columns ————

function take(given) {
  if (!given) return;
  file = given;
  plan = { dates: dayFirst() ? "dmy" : "mdy", same: "skip" };
  chosen = new Set();
  report = null;
  busily(async () => { await readColumns(); return "columns"; });
}

// Also when what the rows are changes, as that decides which fields there are.
async function readColumns() {
  const turn = ++asked;
  if (plan.columns) plan.columns = plan.columns.map((target, index) => (chosen.has(index) ? target : ""));
  const answer = await ask("/import/csv/columns");
  if (turn !== asked) return;
  found = answer;
  Object.assign(plan, { kind: found.kind, headed: found.headed, columns: found.columns.map(({ target }) => target) });
  drawColumns(found);
  byId("csv-dates").querySelector("select").value = plan.dates;
}

function match(select) {
  const index = Number(select.dataset.column), before = plan.columns[index];
  plan.columns[index] = found.columns[index].target = select.value;
  drawChosen(select.closest("li"), found.columns[index]);
  chosen.add(index);
  delete plan.answers?.[index];
  if ([before, select.value].includes("kind")) {
    busily(async () => { await readColumns(); byId("csv-columns").querySelector(`[data-column="${index}"]`)?.focus(); });
  } else drawMatched(found);
}

// ———— Trying it, and making it ————

async function tried() {
  report = await ask("/import/csv");
  drawValues(report.asks);
  drawCheck(report);
  return report.asks.length;
}

const FORWARD = {
  file: () => {
    const pasted = byId("csv-paste").value;
    if (pasted.trim()) take(new File([pasted], "pasted.csv", { type: "text/csv" }));
    else if (file) wizard.go("columns");
    else wizard.fail("Choose a file, or paste the cells.");
  },
  columns: () => busily(async () => ((await tried()) ? "values" : "check")),
  values: () => busily(async () => { plan.answers = answersGiven(); await tried(); return "check"; }),
  check: () => busily(async () => {
    report = await ask("/import/csv", { save: "1" });
    wizard.stale = true;
    drawDone(report);
    if (!wizard.modal.open) reloadWith("Imported");
    return "done";
  }),
};
const BACK = { columns: () => "file", values: () => "columns", check: () => (report.asks.length ? "values" : "columns") };

// ———— The panel ————

if (opener) {
  wizard = new Stepper({
    prefix: "csv", opener, next, forward: FORWARD, back: BACK,
    steps: ["file", "columns", "values", "check", "done"],
    skipped: (step) => step === "values" && !report?.asks.length,
  });
  opener.addEventListener("click", () => wizard.open(wizard.at === "done" ? "file" : wizard.at));
  byId("csv-file").addEventListener("change", ({ target }) => { byId("csv-paste").value = ""; take(target.files[0]); });
  byId("csv-kind").addEventListener("change", ({ target }) => { plan.kind = target.value; busily(readColumns); });
  byId("csv-headed").addEventListener("change", ({ target }) => {
    plan = { ...plan, headed: target.checked, columns: null, answers: {} };
    chosen = new Set();
    busily(readColumns);
  });
  byId("csv-dates").addEventListener("change", ({ target }) => { plan.dates = target.value; });
  byId("csv-columns").addEventListener("change", ({ target }) => match(target));
  byId("csv-leave").addEventListener("click", () => {
    byId("csv-columns").querySelectorAll("select").forEach((select) => { if (select.value === "extra") { select.value = "skip"; match(select); } });
  });
  byId("csv-same").addEventListener("change", ({ target }) => { plan.same = target.value; busily(async () => { await tried(); }); });
  byId("csv-undo").addEventListener("click", ({ target }) => {
    target.disabled = true;
    api("/import/csv/undo", { batch: report.batch }).then(({ count }) => {
      byId("csv-done").textContent = `Undone. ${count === 1 ? "The record it added is" : `The ${count.toLocaleString()} records it added are`} in the trash.`;
      byId("csv-see").hidden = target.hidden = true;
    }).catch(toastError).finally(() => { target.disabled = false; });
  });
}
