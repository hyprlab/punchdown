/* A list to choose from as one types: under a chips field, or at the cursor
 * in the editor. The field keeps the focus and hands its keys over. */
import { get } from "../ui/js/api.js";

let list = null;
let choose = null;

export const suggesting = () => Boolean(list);

export function endSuggest() {
  list?.remove();
  list = null;
}

export async function lookUp(source, text) {
  try {
    return (await get(`/suggest/${source}?q=${encodeURIComponent(text)}`)).found;
  } catch {
    return []; // typing goes on without suggestions
  }
}

// One choice, as a button.
export function pickButton(item) {
  const button = document.createElement("button");
  button.type = "button";
  button.className = "pick";
  button.setAttribute("role", "option");
  if (item.icon) button.append(iconOf(item.icon));
  const label = document.createElement("span");
  label.textContent = item.label;
  button.append(label);
  if (item.hint) {
    const hint = document.createElement("small");
    hint.textContent = item.hint;
    button.append(hint);
  }
  return button;
}

// The server's own icons (icons.py), from the one file that has them all, or
// one a person chose, by its address, drawn as icons.py draws it.
export function iconOf(name) {
  const svg = document.createElementNS("http://www.w3.org/2000/svg", "svg");
  svg.setAttribute("viewBox", "0 0 24 24");
  const chosen = name.startsWith("/");
  const drawn = document.createElementNS("http://www.w3.org/2000/svg", chosen && !name.includes("#") ? "image" : "use");
  drawn.setAttribute("href", chosen ? name : `${document.documentElement.dataset.icons}#i-${name}`);
  if (chosen) svg.classList.add("art", ...name.split("?").slice(1).map((tone) => `art--${tone}`));
  if (drawn.localName === "image") ["width", "height"].forEach((side) => drawn.setAttribute(side, "24"));
  svg.append(drawn);
  return svg;
}

// place: {left, top, bottom} in the window, which the list goes under, or over.
export function suggest(items, place, onPick) {
  endSuggest();
  if (!items.length) return;
  choose = onPick;
  list = document.createElement("div");
  list.className = "suggest";
  list.setAttribute("role", "listbox");
  items.forEach((item, at) => {
    const button = pickButton(item);
    button.classList.toggle("is-current", at === 0);
    // Before the field loses the focus.
    button.addEventListener("pointerdown", (event) => { event.preventDefault(); pick(item); });
    button.item = item;
    list.append(button);
  });
  // Over a window, in it: what is outside can't be clicked.
  (document.activeElement.closest("dialog") ?? document.body).append(list);
  const { offsetHeight: height, offsetWidth: width } = list;
  const under = place.bottom + 6 + height < window.innerHeight;
  list.style.top = `${under ? place.bottom + 6 : Math.max(8, place.top - height - 6)}px`;
  list.style.left = `${Math.max(8, Math.min(place.left, window.innerWidth - width - 8))}px`;
}

function pick(item) {
  const done = choose;
  endSuggest();
  done(item);
}

// True when the key was the list's to handle.
export function suggestKey(event) {
  if (!list) return false;
  const buttons = [...list.children];
  const at = buttons.findIndex((button) => button.classList.contains("is-current"));
  const step = { ArrowDown: 1, ArrowUp: -1 }[event.key];
  if (step) {
    buttons[at].classList.remove("is-current");
    const next = buttons[(at + step + buttons.length) % buttons.length];
    next.classList.add("is-current");
    next.scrollIntoView({ block: "nearest" });
  } else if (event.key === "Enter" || event.key === "Tab") {
    pick(buttons[at].item);
  } else if (event.key === "Escape") {
    endSuggest();
  } else {
    return false;
  }
  event.preventDefault();
  return true;
}
