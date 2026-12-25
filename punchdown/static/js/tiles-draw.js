/* What the steps of connecting to Tiles show (tiles-wizard.js), drawn from the
 * server's answers. Every name is set as text. */
import { byId, el, factRow, more, plural } from "./csv-draw.js";

export const NEW = "new";
export const SKIP = "skip";
const WORDS = { [NEW]: "Not here yet: add it", [SKIP]: "Leave it out" };

const words = (name, about) => el("div", {}, el("strong", { textContent: name }), el("small", { textContent: about }));

// ———— Matches ————

/* The list of everything here is put in a row's select when it is used:
 * a hundred rows of a hundred options each is slow to draw. */
function fill(select, assets) {
  if (select.dataset.filled) return;
  select.dataset.filled = "true";
  const { value } = select;
  select.replaceChildren(
    ...Object.entries(WORDS).map(([key, label]) => new Option(label, key)),
    el("optgroup", { label: "Is the same as" }, ...assets.map(({ id, name, about }) => new Option(about ? `${name} (${about})` : name, id))),
  );
  select.value = value;
}

function chosen(row, { choice }, assets) {
  const asset = assets.find(({ id }) => id === choice);
  row.querySelector("select").replaceChildren(new Option(asset ? asset.name : WORDS[choice], choice));
  delete row.querySelector("select").dataset.filled;
  row.querySelector(".tiles-why").textContent = asset ? [asset.about, row.dataset.why].filter(Boolean).join(" · ") : "";
}

function matchRow(service, assets) {
  const select = el("select", { className: "select" }), tick = el("input", { type: "checkbox" });
  select.setAttribute("aria-label", `${service.name} is`);
  tick.setAttribute("aria-label", `${service.name} is right`);
  const row = el("li", { className: "csv-column tiles-match" },
    el("label", { className: "check", title: "This is right" }, tick),
    words(service.name, [service.about, service.group].filter(Boolean).join(" · ")),
    el("div", {}, select, el("small", { className: "tiles-why" })));
  row.dataset.service = service.id;
  for (const type of ["pointerdown", "focus", "keydown"]) select.addEventListener(type, () => fill(select, assets));
  drawRow(row, service, assets);
  return row;
}

export function drawRow(row, service, assets) {
  row.dataset.why = service.choice === service.match ? service.why.join(", ") : "";
  row.querySelector("input").checked = service.seen;
  // Without a match there is nothing to say yes to.
  row.querySelector(".check").classList.toggle("is-idle", typeof service.choice !== "number");
  chosen(row, service, assets);
}

const GROUPS = [
  ["unsure", "Look closely", ({ match, sure }) => match && !sure],
  ["sure", "Very likely the same", ({ match, sure }) => match && sure],
  ["none", "Nothing like it here", ({ match }) => !match],
];

export function drawMatches({ services, assets }) {
  byId("tiles-matches").replaceChildren(...GROUPS.flatMap(([key, label, test]) => {
    const rows = services.filter(test);
    if (!rows.length) return [];
    const all = el("button", { type: "button", className: "btn btn--xs", textContent: `All ${rows.length.toLocaleString()} are right` });
    all.dataset.all = key;
    all.hidden = key === "none" || rows.length === 1;
    const list = el("ul", { className: "csv-columns" }, ...rows.map((service) => matchRow(service, assets)));
    const group = el("section", { className: "tiles-group" }, el("div", { className: "block-head" }, el("h5", { className: "rail-title", textContent: label }), all), list);
    group.dataset.group = key;
    return [group];
  }));
  drawSum(services);
}

export function drawSum(services) {
  const matched = services.filter(({ choice }) => typeof choice === "number").length;
  const left = services.filter(({ seen }) => !seen).length;
  const wait = left ? ` ${plural(left, "is", "are")} left to check.` : "";
  byId("tiles-sum").textContent = services.length ? `${matched.toLocaleString()} of ${plural(services.length, "service")} matched.${wait}` : "Every service in Tiles is matched.";
}

// ———— New records ————

export function drawNew(services, kinds) {
  byId("tiles-new-sum").textContent = `${plural(services.length, "service")} to add. Say what each one is.`;
  byId("tiles-new").replaceChildren(el("ul", { className: "csv-columns" }, ...services.map((service) => {
    const select = el("select", { className: "select" }, new Option(WORDS[SKIP], SKIP), ...kinds.map(({ label, options }) => (
      el("optgroup", { label }, ...options.map((kind) => new Option(kind.label, kind.value))))));
    select.value = service.kind;
    select.dataset.service = service.id;
    select.setAttribute("aria-label", `${service.name} is a`);
    return el("li", { className: "csv-column" }, words(service.name, [service.about, service.group].filter(Boolean).join(" · ")), select);
  })));
}

export const kindsGiven = () => [...byId("tiles-new").querySelectorAll("select")].map(({ dataset, value }) => [dataset.service, value]);

// ———— What it does ————

const STATES = { new: "New", changed: "Filled in", same: "Matched" };

function summary({ saved, matched, total, changed, left }) {
  const parts = [`${plural(matched, "service")} ${saved || matched !== 1 ? "" : "is "}matched`];
  if (total) parts.push(`${plural(total, "record")} ${saved ? "added" : "to add"}`);
  if (changed) parts.push(`${changed.toLocaleString()} ${changed === 1 ? "has" : "have"} something filled in here`);
  if (left) parts.push(`${left.toLocaleString()} left out`);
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
