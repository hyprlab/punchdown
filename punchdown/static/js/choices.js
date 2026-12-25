/* A field that is a dropdown of things to tick (offers.py). The rows of a list
 * share one popover, filled from the row it was opened for. The value is text
 * ("Ethernet, LAN") in the field's hidden input, or chips (chips.js), and what
 * isn't on the list is the person's own, ticked below it. */
import { chipItems, setUpChips, tagName, tickChips } from "./chips.js";
import { derived } from "./derive.js";
import { fillMaker, makerFor, setUpSearch } from "./model-search.js";

const same = (a, b) => a.toLowerCase() === b.toLowerCase();
const boxesIn = (pop) => [...pop.querySelectorAll("input[type=checkbox]")];
const single = (pop) => pop.matches("[data-single]");
const typedIn = (pop) => pop.querySelector("[data-choice-own]");
const isChips = (field) => field.matches(".chips");
const trimmed = (texts) => texts.map((text) => text.trim()).filter(Boolean);
// Where there is only one, its commas are its own.
const parts = (pop, text) => trimmed(single(pop) ? [text] : text.split(/[,\n]/));

// The button says what is chosen.
export function showChoice(field) {
  const { value } = field.querySelector("input");
  const button = field.querySelector("button");
  button.textContent = value || button.dataset.empty;
  button.title = value;
  button.classList.toggle("is-empty", !value);
  button.setAttribute("aria-label", value ? `${button.dataset.label}: ${value}` : button.dataset.label);
}

function addBox(pop, group, { value, label, hint, maker, icon }, checked) {
  const row = pop.querySelector("template").content.firstElementChild.cloneNode(true);
  const box = row.querySelector("input");
  row.querySelector("span").textContent = label;
  Object.assign(box, { value, checked });
  if (maker) box.dataset.maker = maker;
  if (icon) box.dataset.icon = icon;
  if (hint) row.append(Object.assign(document.createElement("small"), { textContent: hint }));
  group.append(row);
}

function filter(form, pop) {
  const words = typedIn(pop).value.toLowerCase().trim();
  const maker = makerFor(form, pop);
  const others = (row) => maker && !same(row.querySelector("input").dataset.maker ?? maker, maker);
  pop.querySelectorAll(".choices-list .menuopt").forEach((row) => { row.hidden = !row.textContent.toLowerCase().includes(words) || others(row); });
}

// What the server found, but for what is on the list already.
function showFound(pop, { options, more }) {
  const group = pop.querySelector("[data-found]");
  group.querySelectorAll("label").forEach((row) => row.remove());
  for (const option of options) {
    const box = boxesIn(pop).find((other) => same(other.value, option.value));
    if (box) box.parentElement.hidden = false;
    else addBox(pop, group, option, false);
  }
  const rest = pop.querySelector("[data-more]");
  rest.hidden = !more;
  rest.textContent = `${more.toLocaleString()} more. Keep typing to narrow them down.`;
  pop.dataset.best = options[0]?.value ?? "";
}

function showDerived(form, pop) {
  const group = pop.querySelector("[data-derived]");
  group.querySelectorAll("label").forEach((row) => row.remove());
  const found = derived(form, pop).filter((text) => !boxesIn(pop).some((box) => same(box.value, text)));
  found.forEach((text) => addBox(pop, group, { value: text, label: text }, false));
  group.hidden = !found.length;
}

function load(form, pop, field) {
  pop.querySelector(".choices-own").replaceChildren();
  typedIn(pop).value = "";
  showDerived(form, pop);
  filter(form, pop);
  const chosen = isChips(field) ? chipItems(field) : parts(pop, field.querySelector("input").value).map((text) => ({ value: text, label: text }));
  const boxes = boxesIn(pop);
  boxes.forEach((box) => { box.checked = chosen.some((item) => same(item.value, box.value)); });
  chosen.filter((item) => !boxes.some((box) => same(item.value, box.value)))
    .forEach((item) => addBox(pop, pop.querySelector(".choices-own"), item, true));
}

function store(pop, field) {
  const chosen = boxesIn(pop).filter((box) => box.checked);
  if (isChips(field)) {
    tickChips(field, chosen.map((box) => ({ value: box.value, label: box.parentElement.querySelector("span").textContent, icon: box.dataset.icon })));
    return;
  }
  const input = field.querySelector("input");
  input.value = chosen.map((box) => box.value).join(", ");
  showChoice(field);
  input.dispatchEvent(new Event("input", { bubbles: true }));
}

// Where one is all there can be, the last chosen.
function keepOnly(pop, name) {
  boxesIn(pop).forEach((box) => { box.checked &&= same(box.value, name); });
}

// True when what was typed is now ticked.
function addTyped(form, pop, field) {
  const typed = typedIn(pop);
  if (!pop.querySelector("[data-choice-add]")) return false; // only what is listed
  const names = parts(pop, typed.value).map((name) => (isChips(field) ? tagName(name) : name));
  typed.value = "";
  filter(form, pop);
  for (const name of names) {
    const box = boxesIn(pop).find((other) => same(other.value, name));
    if (box) box.checked = true;
    else addBox(pop, pop.querySelector(".choices-own"), { value: name, label: name }, true);
  }
  if (!names.length) return false;
  if (single(pop)) keepOnly(pop, names.at(-1));
  store(pop, field);
  return true;
}

// Whether what is typed is meant to be added: not when it only found others.
function isNew(pop) {
  const typed = typedIn(pop).value.trim();
  return boxesIn(pop).some((box) => same(box.value, typed)) || !pop.querySelector(".choices-list .menuopt:not([hidden])");
}

async function onEnter(form, pop, field, find) {
  if (find && typedIn(pop).value.trim()) {
    await find(typedIn(pop).value.trim());
    const best = boxesIn(pop).find((box) => box.value === pop.dataset.best);
    if (best) { best.click(); return; }
  }
  if (addTyped(form, pop, field)) {
    if (single(pop)) pop.hidePopover();
  } else if (typedIn(pop).value) {
    pop.querySelector(".menuopt:not([hidden]) input")?.click(); // the first one found
  }
}

function setUpPopover(form, pop) {
  let field = form.querySelector(`[popovertarget="${pop.id}"]`)?.parentElement;
  const find = pop.dataset.search && setUpSearch(form, pop, (found) => { filter(form, pop); showFound(pop, found); });
  form.addEventListener("click", (event) => {
    const button = event.target.closest(`[popovertarget="${pop.id}"]`);
    if (!button) return;
    const other = pop.matches(":popover-open") && field !== button.parentElement;
    // The browser would only close it: it is open, for another row.
    if (other) { event.preventDefault(); pop.hidePopover(); }
    field = button.parentElement;
    if (other) pop.showPopover();
  }, true);
  pop.addEventListener("beforetoggle", (event) => {
    if (event.newState !== "open") {
      if (isNew(pop)) addTyped(form, pop, field); // typed, and then clicked away
      return;
    }
    load(form, pop, field);
    find?.("");
  });
  pop.addEventListener("toggle", (event) => {
    if (event.newState !== "open") return;
    // Ready to type in, but not where that brings up a keyboard over the list.
    if (!window.matchMedia("(pointer: coarse)").matches) typedIn(pop).focus({ preventScroll: true });
    else if (field.contains(document.activeElement)) document.activeElement.blur();
  });
  pop.addEventListener("input", ({ target }) => {
    if (target === typedIn(pop)) {
      filter(form, pop);
      find?.(target.value.trim());
      return;
    }
    typedIn(pop).value = ""; // it has been found
    filter(form, pop);
    if (target.checked) fillMaker(form, target.dataset.maker, showChoice);
    if (single(pop) && target.checked) keepOnly(pop, target.value);
    store(pop, field);
    if (single(pop)) pop.hidePopover();
  });
  pop.querySelector("[data-choice-add]")?.addEventListener("click", () => {
    if (addTyped(form, pop, field) && single(pop)) pop.hidePopover();
    else typedIn(pop).focus();
  });
  pop.addEventListener("keydown", (event) => {
    if (event.key !== "Enter" || event.target !== typedIn(pop)) return;
    event.preventDefault();
    onEnter(form, pop, field, find);
  });
}

// The chips fields, and every popover of the form.
export function setUpChoices(form) {
  setUpChips(form);
  form.querySelectorAll("[data-choices]").forEach((pop) => setUpPopover(form, pop));
}
