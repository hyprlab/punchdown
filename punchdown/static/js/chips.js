/* A field that holds several chosen things as chips: tags, which can be new,
 * and hardware or software, which has to be in the library. */
import { endSuggest, iconOf, lookUp, suggest, suggestKey, suggesting } from "./suggest.js";

const chipsIn = (field) => [...field.querySelectorAll(".chipin")];
const isTags = (field) => field.dataset.source === "tag";
// The names of assets seen here, for a draft that holds only their ids.
const names = new Map();

export function chipValues(field) {
  return chipsIn(field).map((chip) => (isTags(field) ? chip.dataset.value : Number(chip.dataset.value)));
}

function remember(field) {
  try {
    const known = JSON.parse(sessionStorage.getItem("chip-names") || "{}");
    chipsIn(field).forEach((chip) => {
      const icon = chip.dataset.icon || "";
      known[chip.dataset.value] = { label: chip.querySelector("span").textContent, icon };
      names.set(chip.dataset.value, known[chip.dataset.value]);
    });
    sessionStorage.setItem("chip-names", JSON.stringify(known));
  } catch { /* private browsing */ }
}

function named(value) {
  if (names.has(String(value))) return names.get(String(value));
  try { return JSON.parse(sessionStorage.getItem("chip-names") || "{}")[value]; } catch { return undefined; }
}

function add(field, { value, label, icon }) {
  const wanted = String(value);
  if (chipsIn(field).some((chip) => chip.dataset.value === wanted)) return;
  if (field.dataset.chips === "host_id") chipsIn(field).forEach((chip) => chip.remove());
  const chip = document.createElement("span");
  chip.className = "chipin";
  chip.dataset.value = wanted;
  if (icon) { chip.dataset.icon = icon; chip.append(iconOf(icon)); }
  const words = document.createElement("span");
  words.textContent = label;
  const remove = document.createElement("button");
  remove.type = "button";
  remove.setAttribute("aria-label", `Remove ${label}`);
  remove.append(iconOf("close"));
  chip.append(words, remove);
  field.insertBefore(chip, field.querySelector("input"));
  if (!isTags(field)) remember(field);
}

export function setChips(field, values) {
  if (!isTags(field)) remember(field);
  chipsIn(field).forEach((chip) => chip.remove());
  for (const value of values) {
    const item = isTags(field) ? { label: value } : named(value);
    if (item) add(field, { ...item, value });
  }
}

// What is chosen, and choosing it all at once: for the popover (choices.js).
export const chipItems = (field) => chipsIn(field).map((chip) => ({ value: chip.dataset.value, label: chip.querySelector("span").textContent }));

export function tickChips(field, items) {
  const kept = new Set(items.map((item) => item.value));
  chipsIn(field).filter((chip) => !kept.has(chip.dataset.value)).forEach((chip) => chip.remove());
  items.forEach((item) => add(field, item));
  changed(field);
}

export const tagName = (word) => word.trim().replace(/^#/, "").toLowerCase().replace(/\s+/g, "-");

const changed = (field) => field.dispatchEvent(new Event("input", { bubbles: true }));

function addTyped(field, input) {
  if (!isTags(field)) return;
  for (const word of input.value.split(",")) {
    const tag = tagName(word);
    if (tag) add(field, { value: tag, label: tag });
  }
  input.value = "";
  changed(field);
}

async function offer(field, input) {
  const typed = input.value.trim().replace(/^#/, "");
  const found = await lookUp(field.dataset.source, typed);
  if (document.activeElement !== input || input.value.trim().replace(/^#/, "") !== typed) return;
  const chosen = new Set(chipsIn(field).map((chip) => chip.dataset.value));
  const items = found.filter((item) => !chosen.has(String(item.value)));
  if (isTags(field) && typed && !found.some((item) => item.value === typed)) items.unshift({ value: null, label: typed, hint: "New tag" });
  suggest(items, field.getBoundingClientRect(), (item) => {
    if (item.value === null) { addTyped(field, input); return; }
    add(field, item);
    input.value = "";
    changed(field);
  });
}

function onKey(field, input, event) {
  if (suggestKey(event)) return;
  if (event.key === "Enter" || event.key === ",") {
    event.preventDefault();
    if (input.value.trim()) addTyped(field, input);
  } else if (event.key === "Backspace" && !input.value) {
    chipsIn(field).at(-1)?.remove();
    changed(field);
  }
}

export function setUpChips(form) {
  for (const field of form.querySelectorAll("[data-chips]")) {
    const input = field.querySelector("input");
    if (!isTags(field)) remember(field);
    input.addEventListener("input", (event) => { event.stopPropagation(); offer(field, input); });
    input.addEventListener("keydown", (event) => onKey(field, input, event));
    input.addEventListener("blur", () => {
      if (suggesting()) endSuggest();
      if (isTags(field) && input.value.trim()) addTyped(field, input);
    });
    field.addEventListener("click", (event) => {
      const chip = event.target.closest("button")?.closest(".chipin");
      if (chip) { chip.remove(); changed(field); }
      // The field opens the list too, until something is being typed in it.
      else if (!event.target.closest("button") && !input.value) field.querySelector("[popovertarget]").click();
    });
  }
}
