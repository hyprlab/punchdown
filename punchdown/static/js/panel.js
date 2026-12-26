/* The panel on the right: forms the server renders, opened by anything with
 * data-panel="<url>". What is typed is kept as a draft (drafts.js), so closing
 * it, opening another form or reloading the page loses nothing.
 *
 * A kind of form registers what it needs with onForm(name, setup); setup may
 * return a function to run when the form goes. */
import { api, setBusy } from "../ui/js/api.js";
import { ask } from "../ui/js/ask.js";
import { formError, openDialogElement, prefersReducedMotion } from "../ui/js/dom.js";
import { setSidebar } from "../ui/js/sidebar.js";
import { toast, toastError } from "../ui/js/toast.js";
import { clearDraft, keepDraft, readDraft } from "./drafts.js";
import { collect, fill } from "./forms.js";
import { widens } from "./panel-grip.js";

const panel = document.getElementById("panel");
const OPEN_KEY = "panel-open";
const setups = {};
let slot = null;
let leaveForm = null;
let opener = null;

export function onForm(name, setup) { setups[name] = setup; }
export const isOpen = () => Boolean(panel) && !panel.inert;

function remembered(url) {
  try {
    if (url) sessionStorage.setItem(OPEN_KEY, JSON.stringify({ url, path: location.pathname }));
    else sessionStorage.removeItem(OPEN_KEY);
  } catch { /* private browsing: a reload just doesn't bring the panel back */ }
}

export async function load(url) {
  let response;
  try {
    // X-CSRF makes the server answer an error in JSON rather than with a page.
    response = await fetch(url, { headers: { "X-CSRF": "panel" } });
  } catch {
    throw new Error("Can't reach the server.");
  }
  if (!response.ok) {
    const { error } = await response.json().catch(() => ({}));
    throw new Error(error || "This can't be opened.");
  }
  return response.text();
}

// slide: whether it comes in from the side; not when it was open before a reload.
export async function openPanel(url, { slide = true } = {}) {
  if (!isOpen()) opener = document.activeElement;
  let html;
  try {
    html = await load(url);
  } catch (err) {
    remembered(null);
    toastError(err);
    return;
  }
  leaveForm?.();
  const wasOpen = isOpen();
  const width = panel.offsetWidth;
  slot.innerHTML = html;
  setSidebar(false);
  panel.inert = false;
  panel.classList.remove("is-closing");
  if (slide && !wasOpen && !panel.closest("dialog")) panel.classList.add("is-opening");
  remembered(url);
  start(slot.firstElementChild, url);
  if (wasOpen && panel.offsetWidth !== width && !prefersReducedMotion()) {
    panel.animate({ width: [`${width}px`, `${panel.offsetWidth}px`] }, { duration: 280, easing: "cubic-bezier(.2, .8, .3, 1)" });
  }
}

function start(first, url) {
  const form = slot.querySelector("[data-form]");
  panel.toggleAttribute("data-wide", form.dataset.form === "document");
  if (form.tagName === "FORM") {
    form.dataset.url = url;
    form.dataset.draft = form.dataset.key.endsWith(":new") ? url : form.dataset.key;
    bringBack(form, url);
  }
  leaveForm = setups[form.dataset.form]?.(form) || null;
  (slot.querySelector("[autofocus]") || first.querySelector(".panel-title") || first).focus({ preventScroll: true });
}

function bringBack(form, url) {
  form.dataset.clean = JSON.stringify(collect(form));
  const draft = readDraft(form.dataset.draft);
  if (!draft) return;
  fill(form, draft);
  toast("Your unsaved changes are back", "Start over", () => {
    form.dataset.clean = JSON.stringify(collect(form)); // or it is kept again while the new form loads
    clearDraft(form.dataset.draft);
    openPanel(url);
  });
}

const changed = (form) => form.dataset.clean !== JSON.stringify(collect(form));

function saveDraft(form) {
  if (changed(form)) keepDraft(form.dataset.draft, collect(form));
  else clearDraft(form.dataset.draft);
}

function keepTyped() {
  const form = slot.querySelector("form[data-form]");
  // Not during a save, which clears the draft and leaves the page.
  if (form && isOpen() && !form.querySelector('[aria-busy="true"]')) saveDraft(form);
}

export function closePanel() {
  if (!isOpen()) return;
  const form = slot.querySelector("form[data-form]");
  if (form) saveDraft(form);
  if (form && changed(form)) {
    toast("Kept as a draft", "Discard", () => clearDraft(form.dataset.draft));
  }
  leaveForm?.();
  leaveForm = null;
  remembered(null);
  panel.classList.remove("is-opening");
  panel.classList.add("is-closing");
  panel.inert = true;
  const gone = () => { panel.classList.remove("is-closing"); if (panel.inert) slot.replaceChildren(); };
  if (prefersReducedMotion() || panel.closest("dialog")) gone();
  else setTimeout(gone, 240); // as long as panel-out
  if (opener?.isConnected) opener.focus({ preventScroll: true });
}

function discard(form) {
  if (form) {
    const kept = collect(form);
    const key = form.dataset.draft;
    const had = changed(form);
    form.dataset.clean = JSON.stringify(kept);
    clearDraft(key);
    if (had) toast("Changes discarded", "Undo", () => { keepDraft(key, kept); openPanel(form.dataset.url); });
  }
  closePanel();
}

async function send(form, force = false) {
  const button = form.querySelector('[type="submit"]');
  const problem = form.querySelector("[data-error]");
  formError(problem);
  setBusy(button, true);
  try {
    await form.ready?.();
    const saved = await api(form.getAttribute("action"), { ...collect(form, { secrets: true }), force });
    clearDraft(form.dataset.draft);
    remembered(null);
    // The setup guide adds one thing after another, so it stays.
    if (!panel.dispatchEvent(new Event("panel:saved", { cancelable: true }))) {
      form.dataset.clean = JSON.stringify(collect(form));
      closePanel();
    } else if (saved.url === location.pathname) location.reload();
    else location.assign(saved.url);
  } catch (err) {
    setBusy(button, false);
    if (/changed somewhere else/.test(err.message)) await overwrite(form, err);
    else formError(problem, err.message);
  }
}

async function overwrite(form, err) {
  const yes = await ask({
    title: "Save over the newer version?",
    text: `${err.message} Saving replaces that version with yours. Cancel to keep editing: what you typed stays.`,
    action: "Save mine",
    danger: true,
  });
  if (yes) send(form, true);
}

function onClick(event) {
  const link = event.target.closest("[data-panel]");
  if (link && !event.ctrlKey && !event.metaKey) {
    event.preventDefault();
    openPanel(link.dataset.panel);
  } else if (event.target.closest("[data-panel-close]")) {
    closePanel();
  } else if (event.target.closest("[data-panel-discard]")) {
    discard(event.target.closest("form"));
  }
}

// Open, with no window over it but the one it may be in.
function inFront() {
  const dialog = openDialogElement();
  return isOpen() && (!dialog || dialog.contains(panel));
}

function onKey(event) {
  if (!inFront()) return;
  if ((event.ctrlKey || event.metaKey) && (event.key === "s" || event.key === "Enter")) {
    event.preventDefault();
    slot.querySelector("form[data-form]")?.requestSubmit();
  } else if (event.key === "Escape" && !event.defaultPrevented && !document.querySelector("dialog[open], :popover-open")) {
    closePanel();
  }
}

// What was open before a reload, once every form has registered.
export function reopenPanel() {
  if (!panel) return;
  let last = null;
  try { last = JSON.parse(sessionStorage.getItem(OPEN_KEY)); } catch { /* nothing to bring back */ }
  const [entry] = performance.getEntriesByType("navigation");
  if (last && entry?.type === "reload" && last.path === location.pathname) openPanel(last.url, { slide: false });
  else remembered(null);
  // A link to something not written yet, followed without the script.
  const asked = new URLSearchParams(location.search);
  if (asked.get("new")) openPanel(`/docs/form?title=${encodeURIComponent(asked.get("new"))}`);
}

if (panel) {
  const grip = document.createElement("div");
  grip.className = "panel-grip";
  slot = document.createElement("div");
  slot.className = "panel-slot";
  panel.append(grip, slot);
  widens(panel, grip);
  slot.addEventListener("submit", (event) => { event.preventDefault(); if (event.target.matches("[data-form]")) send(event.target); });
  let timer = null;
  slot.addEventListener("input", () => {
    clearTimeout(timer);
    timer = setTimeout(keepTyped, 400);
  });
  document.addEventListener("click", onClick);
  document.addEventListener("keydown", onKey);
  window.addEventListener("pagehide", keepTyped);
}
