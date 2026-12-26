/* What the steps of connecting to Tiles show (tiles-wizard.js), drawn from the
 * server's answers. Every name is set as text. */
import { byId, el, factRow, more, plural } from "./csv-draw.js";
import { pickerButton, sayPicked } from "./picker.js";
import { iconOf } from "./suggest.js";

export const NEW = "new";
export const SKIP = "skip";
// The popovers.
export const RECORDS = "tiles-records";
export const KINDS = "tiles-kinds";

export const isMatch = ({ choice }) => typeof choice === "number";
export const kindsOf = (review) => review.kinds.flatMap(({ options }) => options);
const kindOf = (review, service) => kindsOf(review).find(({ value }) => value === service.kind);

const words = (name, about) => el("div", {}, el("strong", { textContent: name }), el("small", { textContent: about }));
const told = ({ name, about, group }) => words(name, [about, group].filter(Boolean).join(" · "));

// ———— Matches ————

// The tick of a match says it is right; of the rest, that it comes along.
function matchRow(service, review) {
  const tick = el("input", { type: "checkbox", ariaLabel: service.match ? `${service.name} is right` : `Add ${service.name}` });
  const row = el("li", { className: "csv-column tiles-match" }, el("label", { className: "check" }, tick), told(service),
    el("div", {}, pickerButton(RECORDS, `${service.name} is`), el("small", { className: "tiles-why" })));
  row.dataset.service = service.id;
  drawRow(row, service, review);
  return row;
}

export function drawRow(row, service, review) {
  const asset = review.assets.find(({ id }) => id === service.choice);
  const tick = row.querySelector("input"), why = service.choice === service.match ? service.why.join(", ") : "";
  tick.checked = service.match ? service.seen : service.choice !== SKIP;
  // Where a match was taken off there is nothing to say yes to.
  tick.parentElement.classList.toggle("is-idle", Boolean(service.match) && !asset);
  sayPicked(row.querySelector("button"), asset?.name ?? (service.choice === NEW ? "Add a new record" : "Skip"), service.choice === SKIP);
  row.querySelector(".tiles-why").textContent = asset ? [asset.about, why].filter(Boolean).join(" · ") : service.choice === NEW ? kindOf(review, service).label : "";
}

const GROUPS = [
  ["unsure", "Look closely", ({ match, sure }) => match && !sure],
  ["sure", "Very likely the same", ({ match, sure }) => match && sure],
  ["none", "Nothing like it here", ({ match }) => !match],
];

// What a group can have done to all of it at once.
function allOf(key, count) {
  if (key === "none") return el("label", { className: "check" }, el("input", { type: "checkbox", id: "tiles-add-all" }), el("span", { textContent: `Add all ${count.toLocaleString()}` }));
  const all = el("button", { type: "button", className: "btn btn--xs", textContent: `All ${count.toLocaleString()} are right` });
  all.dataset.all = key;
  return all;
}

// Opened and closed by its name, which says how far it is.
function groupHead(key, label, count) {
  const toggle = el("button", { type: "button", className: "tiles-fold" }, iconOf("chevron-right"), el("span", {}, el("span", { textContent: label }), " ", el("small")));
  toggle.setAttribute("aria-controls", `tiles-group-${key}`);
  return el("div", { className: "block-head" }, el("h5", { className: "rail-title" }, toggle), ...(count > 1 ? [allOf(key, count)] : []));
}

export function fold(group, open) {
  group.querySelector(".tiles-fold").ariaExpanded = String(open);
  group.querySelector("ul").hidden = !open;
  // Closed from far down, its name is still in view.
  const top = (part) => part.getBoundingClientRect().top;
  const edge = Math.max(top(group.closest(".steps-body")), document.querySelector(".topbar").offsetHeight);
  if (top(group) < edge) group.scrollIntoView({ block: "start" });
}

export function drawMatches(review) {
  byId("tiles-matches").replaceChildren(...GROUPS.flatMap(([key, label, test]) => {
    const rows = review.services.filter(test);
    if (!rows.length) return [];
    const list = el("ul", { className: "csv-columns", id: `tiles-group-${key}` }, ...rows.map((service) => matchRow(service, review)));
    const group = el("section", { className: "tiles-group" }, groupHead(key, label, rows.length), list);
    group.dataset.group = key;
    return [group];
  }));
  byId("tiles-matches").querySelectorAll(".tiles-group").forEach((group, at) => fold(group, at === 0));
  drawSum(review.services);
}

export function drawSum(services) {
  const count = (test) => services.filter(test).length;
  const matched = count(isMatch), added = count(({ choice }) => choice === NEW), skipped = count(({ choice }) => choice === SKIP);
  const left = count(({ seen }) => !seen);
  const parts = [`${matched.toLocaleString()} matched`, ...(added ? [`${added.toLocaleString()} to add`] : []), ...(skipped ? [`${skipped.toLocaleString()} skipped`] : [])];
  const wait = left ? ` ${plural(left, "match", "matches")} left to check.` : "";
  byId("tiles-sum").textContent = services.length ? `${parts.join(", ")}.${wait}` : "Every service in Tiles is matched.";
  for (const [key, , test] of GROUPS) drawGroupSum(key, services.filter(test));
}

function drawGroupSum(key, services) {
  const group = byId("tiles-matches").querySelector(`[data-group="${key}"]`);
  if (!group) return;
  const some = (count, what) => `${count.toLocaleString()} of ${services.length.toLocaleString()} ${what}`;
  const seen = services.filter((service) => service.seen).length, skipped = services.filter(({ choice }) => choice === SKIP).length;
  group.querySelector(".tiles-fold small").textContent = key === "none" ? some(skipped, "skipped") : some(seen, "checked");
  const button = group.querySelector("[data-all]");
  if (button) button.hidden = seen === services.length;
  if (key === "none") drawAddAll(services);
}

function drawAddAll(rest) {
  const all = byId("tiles-add-all");
  if (!all) return;
  all.checked = rest.every(({ choice }) => choice !== SKIP);
  all.indeterminate = !all.checked && rest.some(({ choice }) => choice !== SKIP);
}

// ———— New records ————

export function drawNew(services, review) {
  drawNewSum(services.length);
  byId("tiles-new").replaceChildren(el("ul", { className: "csv-columns" }, ...services.map((service) => {
    const row = el("li", { className: "csv-column" }, told(service), pickerButton(KINDS, `${service.name} is a`));
    row.dataset.service = service.id;
    drawKind(row, service, review);
    return row;
  })));
}

export function drawKind(row, service, review) {
  sayPicked(row.querySelector("button"), service.choice === SKIP ? "Skip" : kindOf(review, service).label, service.choice === SKIP);
}

export function drawNewSum(count) {
  byId("tiles-new-sum").textContent = `${plural(count, "service")} to add. Say what each one is.`;
}

// ———— What it does ————

const STATES = { new: "New", changed: "Filled in", same: "Matched" };

function summary({ saved, matched, total, changed, left }) {
  const parts = [`${plural(matched, "service")} ${saved || matched !== 1 ? "" : "is "}matched`];
  if (total) parts.push(`${plural(total, "record")} ${saved ? "added" : "to add"}`);
  if (changed) parts.push(`${changed.toLocaleString()} ${changed === 1 ? "has" : "have"} something filled in here`);
  if (left) parts.push(`${left.toLocaleString()} skipped`);
  return `${parts.join(", ").replace(/ {2,}/g, " ")}.`;
}

export function drawCheck(report) {
  byId("tiles-check-sum").textContent = summary(report);
  byId("tiles-made").replaceChildren(...report.made.map(factRow));
  byId("tiles-rows").replaceChildren(...report.rows.map(({ name, says, state }) => {
    const mark = el("span", { className: "csv-state", textContent: STATES[state] });
    mark.dataset.state = state;
    return el("li", { className: "manage-item" }, el("div", { className: "manage-meta" },
      el("span", { className: "manage-title", textContent: name }), el("span", { className: "manage-sub", textContent: says })), mark);
  }), ...more(report.more_rows));
}

export function drawDone(report) {
  byId("tiles-done").textContent = summary(report);
  byId("tiles-undo").hidden = !report.total;
  byId("tiles-notes").replaceChildren(...report.notes.map(({ name, text }) => el("li", {}, el("strong", { textContent: `${name}: ` }), text)));
  const see = byId("tiles-see");
  see.href = "/software?sort=newest";
  see.hidden = false;
}
