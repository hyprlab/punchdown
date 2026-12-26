/* Picking one thing from a long list, in the popover the forms have
 * (choices.js): what is likeliest first, and a field that narrows it down.
 * One popover serves the buttons of every row. */
import { el } from "./csv-draw.js";
import { readyToType, shareAmong } from "./shared-popover.js";
import { iconOf } from "./suggest.js";

// "Baïkal" is found by "baikal".
const plain = (text) => text.normalize("NFD").replace(/\p{M}/gu, "").toLowerCase();

// Where the words are: 0 starts the name, 1 in it, 2 in what is said of it, -1 nowhere.
function rank({ label, hint = "" }, words) {
  const name = plain(label), all = `${name} ${plain(hint)}`;
  if (!words.every((word) => all.includes(word))) return -1;
  if (name.startsWith(words[0] ?? "")) return 0;
  return words.every((word) => name.includes(word)) ? 1 : 2;
}

// What to do rather than what to pick has no heading, and goes by its name alone.
function narrowed({ heading, options }, words) {
  const ranked = options.map((option) => ({ option, at: rank(heading ? option : { label: option.label }, words) })).filter(({ at }) => at >= 0);
  return { heading, options: ranked.sort((a, b) => a.at - b.at) };
}

export class Picker {
  /* id: what the buttons name in popovertarget. offer(button) answers with
   * {groups: [{heading, options: [{value, label, hint, icon}]}], value}, and
   * pick(button, option) is told what was chosen. */
  constructor({ id, label, root, host, wide = false, offer, pick }) {
    Object.assign(this, { offer, pick, button: null, groups: [], value: null });
    this.list = el("div", { className: "choices-list", id: `${id}-list`, role: "listbox", ariaLabel: label });
    this.none = el("p", { className: "hint", textContent: "Nothing has that in its name." });
    this.input = el("input", { className: "input", placeholder: "Find", autocomplete: "off", autocapitalize: "off", spellcheck: false, enterKeyHint: "done", role: "combobox", ariaLabel: "Find", ariaExpanded: "true", ariaAutoComplete: "list" });
    this.input.setAttribute("aria-controls", this.list.id);
    this.pop = el("div", { className: `popover choices picker${wide ? " picker--wide" : ""}`, id, popover: "auto", role: "dialog", ariaLabel: label },
      this.list, el("div", { className: "choices-add" }, this.input));
    host.append(this.pop);
    shareAmong(root, this.pop, (button) => { this.button = button; });
    this.listen();
  }

  listen() {
    this.pop.addEventListener("beforetoggle", (event) => { if (event.newState === "open") this.load(); });
    this.pop.addEventListener("toggle", (event) => {
      if (event.newState !== "open") return;
      // It stays where it is while it is narrowed down.
      this.list.style.minHeight = `${this.list.offsetHeight}px`;
      this.list.querySelector(".is-active")?.scrollIntoView({ block: "nearest" });
      readyToType(this.input, this.button);
    });
    this.input.addEventListener("input", () => this.draw());
    this.input.addEventListener("keydown", (event) => this.key(event));
    this.list.addEventListener("click", ({ target }) => this.choose(target.closest(".menuopt")));
  }

  load() {
    Object.assign(this, this.offer(this.button));
    this.input.value = "";
    this.list.style.minHeight = "";
    this.draw();
  }

  draw() {
    const words = plain(this.input.value).split(/\s+/).filter(Boolean);
    const groups = this.groups.map((group) => narrowed(group, words)).filter(({ options }) => options.length);
    this.list.replaceChildren(...groups.map(({ heading, options }) => el("div", { className: "choices-group", role: "group", ariaLabel: heading ?? "" },
      ...(heading ? [el("p", { className: "menupop-head", textContent: heading })] : []), ...options.map(({ option }) => this.row(option)))));
    if (!groups.length) this.list.replaceChildren(this.none);
    const rows = this.rows(), found = groups.flatMap(({ options }) => options.map(({ at }) => at));
    this.list.scrollTop = 0;
    this.mark(words.length ? rows[found.indexOf(Math.min(...found))] : rows.find((row) => row.matches(".is-active")) ?? rows[0]);
  }

  row(option) {
    const { value, label, hint, icon } = option, chosen = value === this.value;
    const row = el("button", { type: "button", className: `menuopt${chosen ? " is-active" : ""}`, role: "option", tabIndex: -1, ariaSelected: String(chosen) },
      ...(icon ? [iconOf(icon)] : []), el("span", { textContent: label }), ...(hint ? [el("small", { textContent: hint })] : []));
    return Object.assign(row, { option, id: `${this.list.id}-${value}` });
  }

  rows() { return [...this.list.querySelectorAll(".menuopt")]; }

  // The one the keys are at, while the field keeps the focus.
  mark(row) {
    this.list.querySelector(".is-current")?.classList.remove("is-current");
    row?.classList.add("is-current");
    row?.scrollIntoView({ block: "nearest" });
    if (row) this.input.setAttribute("aria-activedescendant", row.id); else this.input.removeAttribute("aria-activedescendant");
  }

  key(event) {
    const rows = this.rows(), at = rows.findIndex((row) => row.matches(".is-current"));
    const step = { ArrowDown: 1, ArrowUp: -1 }[event.key];
    if (step && rows.length) {
      this.mark(rows[(at + step + rows.length) % rows.length]);
    } else if (event.key === "Enter") this.choose(rows[at]);
    else return;
    event.preventDefault();
  }

  choose(row) {
    if (!row) return;
    this.pop.hidePopover();
    this.button.focus();
    this.pick(this.button, row.option);
  }
}

// The button of a row, and saying on it what is chosen.
export function pickerButton(id, label) {
  const button = el("button", { type: "button", className: "select" });
  button.setAttribute("popovertarget", id);
  button.dataset.label = label;
  return button;
}

export function sayPicked(button, text, quiet = false) {
  button.textContent = button.title = text;
  button.ariaLabel = `${button.dataset.label}: ${text}`;
  button.classList.toggle("is-empty", quiet);
}

// Everything here to pick from: those alike first, and those taken last.
export function assetGroups(assets, alike, taken = new Map()) {
  const byIdOf = new Map(assets.map((asset) => [asset.id, asset]));
  const first = alike.filter(({ id }) => byIdOf.has(id));
  const firsts = new Set(first.map(({ id }) => id));
  const option = ({ id, name, about, icon }, hint = about) => ({ value: id, label: name, hint: hint.replace(/https?:\/\//, ""), icon });
  const rest = assets.filter(({ id }) => !firsts.has(id));
  return [
    { heading: "Most alike", options: first.map(({ id, why }) => option(byIdOf.get(id), taken.has(id) ? `Matched with ${taken.get(id)}` : why)) },
    { heading: first.length ? "Everything else" : "Everything here", options: rest.filter(({ id }) => !taken.has(id)).map((asset) => option(asset)) },
    { heading: "Matched already", options: rest.filter(({ id }) => taken.has(id)).map((asset) => option(asset, `With ${taken.get(asset.id)}`)) },
  ];
}
