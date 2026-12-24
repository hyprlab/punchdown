/* Search: the field in the topbar of every screen. Typing in it fills the
 * pane with results, and clearing it brings back what was there. The query is
 * the whole state: the filters beside the results only change its text. */
import { plainKey, openDialogElement } from "../ui/js/dom.js";
import { toastError } from "../ui/js/toast.js";
import { fetchScreen, keepScreen, showScreen } from "./page.js";
import { watchPager } from "./paging.js";

const form = document.getElementById("search-form");
const input = document.getElementById("search-input");
const clear = document.getElementById("search-clear");
const WAIT = 130; // ms after the last key
let putBack = null; // the screen search took the place of
let timer = null;
let turn = 0;

const address = (query) => `/search${query ? `?q=${encodeURIComponent(query)}` : ""}`;
const onSearchPage = () => location.pathname === "/search";

async function run(query) {
  const mine = ++turn;
  let screen;
  try {
    screen = await fetchScreen(address(query));
  } catch (err) {
    toastError(err);
    return;
  }
  if (mine !== turn) return; // something newer was typed
  if (onSearchPage()) {
    history.replaceState(null, "", address(query));
  } else {
    putBack = { restore: keepScreen(), path: location.pathname + location.search };
    history.pushState(null, "", address(query));
  }
  showScreen(screen);
  window.scrollTo(0, 0);
  watchPager();
}

function leave() {
  clearTimeout(timer);
  turn++;
  input.value = "";
  sync();
  if (putBack) history.back(); // popstate puts the screen back
  else if (onSearchPage()) run("");
}

function sync() {
  clear.hidden = !input.value;
}

function setQuery(query) {
  input.value = query;
  sync();
  clearTimeout(timer);
  if (query.trim()) run(query.trim());
  else leave();
}

// The arrow keys go through the results while the field keeps the focus.
function move(step) {
  const hits = [...document.querySelectorAll("#hits .hit")];
  if (!hits.length) return;
  const at = hits.findIndex((hit) => hit.classList.contains("is-current"));
  const next = Math.max(0, Math.min(hits.length - 1, at + step));
  hits[at]?.classList.remove("is-current");
  hits[next].classList.add("is-current");
  hits[next].scrollIntoView({ block: "nearest" });
}

function openCurrent() {
  const hit = document.querySelector("#hits .hit.is-current") || document.querySelector("#hits .hit");
  hit?.querySelector(".card-link").click();
}

function onKey(event) {
  if (event.key === "ArrowDown" || event.key === "ArrowUp") {
    event.preventDefault();
    move(event.key === "ArrowDown" ? 1 : -1);
  } else if (event.key === "Escape") {
    event.stopPropagation();
    if (input.value) leave();
    else input.blur();
  }
}

function focusField() {
  document.querySelector("[data-close-sidebar]")?.click();
  input.focus();
  input.select();
}

function onShortcut(event) {
  const palette = (event.ctrlKey || event.metaKey) && event.key.toLowerCase() === "k";
  if (openDialogElement() || !(palette || (event.key === "/" && plainKey(event)))) return;
  event.preventDefault();
  focusField();
}

if (form) {
  sync();
  input.addEventListener("input", () => {
    sync();
    clearTimeout(timer);
    const query = input.value.trim();
    if (query) timer = setTimeout(run, WAIT, query);
    else if (putBack || onSearchPage()) leave();
  });
  input.addEventListener("keydown", onKey);
  form.addEventListener("submit", (event) => {
    event.preventDefault();
    // Results still on their way: Enter waits for them rather than for a second press.
    if (onSearchPage() && document.querySelector("#hits .hit")) openCurrent();
    else if (input.value.trim()) setQuery(input.value);
  });
  clear.addEventListener("click", () => { leave(); input.focus(); });
  document.addEventListener("keydown", onShortcut);
  document.addEventListener("click", (event) => {
    if (event.target.closest("[data-focus-search]")) focusField();
    const link = event.target.closest("a[data-query]");
    if (!link || event.ctrlKey || event.metaKey || event.shiftKey) return;
    event.preventDefault();
    setQuery(link.dataset.query);
  });
  window.addEventListener("popstate", () => {
    if (putBack && location.pathname + location.search === putBack.path) {
      putBack.restore();
      putBack = null;
      input.value = "";
      sync();
    } else {
      location.reload();
    }
  });
}
