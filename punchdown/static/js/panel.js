/* The forms in the panel beside the page (ui/js/panel.js), which the server
 * renders: anything with data-panel="<url>" opens one. What is typed is kept as
 * a draft (drafts.js), so closing it, opening another form or going to another
 * page loses nothing.
 *
 * A kind of form registers what it needs with onForm(name, setup); setup may
 * return a function to run when the form goes. */
import { api, setBusy } from "../ui/js/api.js";
import { ask } from "../ui/js/ask.js";
import { markRestoring } from "../ui/js/dialogs.js";
import { formError, openDialogElement, prefersReducedMotion } from "../ui/js/dom.js";
import { closePanel, isPanelOpen, openPanel as slideIn, setPanelWidth } from "../ui/js/panel.js";
import { remember } from "../ui/js/restore.js";
import { setSidebar } from "../ui/js/sidebar.js";
import { toast, toastError } from "../ui/js/toast.js";
import { clearDraft, keepDraft, readDraft } from "./drafts.js";
import { collect, fill } from "./forms.js";

const panel = document.getElementById("panel");
const slot = panel?.querySelector(".panel-slot");
const SLIDE = 300; // ms, past the panel's way out
const setups = {};
let shown = null; // the address of the form in it
let leaveForm = null;

export function onForm(name, setup) { setups[name] = setup; }
export const isOpen = () => isPanelOpen("panel");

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

// restoring: it was open on the page before this one, or before a reload.
export async function openPanel(url, { restoring = false } = {}) {
  let html;
  try {
    html = await load(url);
  } catch (err) {
    toastError(err);
    return;
  }
  leaveForm?.();
  shown = url;
  const form = show(html, restoring);
  if (restoring && performance.getEntriesByType("navigation")[0]?.type !== "reload") form.dataset.elsewhere = "1";
  start(form);
  if (!restoring) (slot.querySelector("[data-autofocus]") || slot.querySelector(".sidepanel-title")).focus({ preventScroll: true });
}

// The panel slides in with the form, or turns to it when it is open already.
function show(html, restoring) {
  const wasOpen = isOpen();
  const width = panel.offsetWidth;
  slot.innerHTML = html;
  const form = slot.querySelector("[data-form]");
  setPanelWidth(panel, form.dataset.form === "document" ? "document" : "");
  if (restoring) markRestoring(panel);
  if (wasOpen) setSidebar(false); else slideIn("panel");
  if (wasOpen && panel.offsetWidth !== width && !prefersReducedMotion()) {
    panel.animate({ width: [`${width}px`, `${panel.offsetWidth}px`] }, { duration: 280, easing: "cubic-bezier(.2, .8, .3, 1)" });
  }
  return form;
}

function start(form) {
  if (form.tagName === "FORM") {
    form.dataset.draft = form.dataset.key.endsWith(":new") ? shown : form.dataset.key;
    bringBack(form, shown);
  }
  leaveForm = setups[form.dataset.form]?.(form) || null;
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

function onClosing() {
  const form = slot.querySelector("form[data-form]");
  if (form) saveDraft(form);
  if (form && changed(form)) {
    toast("Kept as a draft", "Discard", () => clearDraft(form.dataset.draft));
  }
  leaveForm?.();
  leaveForm = null;
  setTimeout(() => { if (!isOpen()) slot.replaceChildren(); }, SLIDE);
}

function discard(form) {
  if (form) {
    const kept = collect(form);
    const key = form.dataset.draft;
    const url = shown;
    const had = changed(form);
    form.dataset.clean = JSON.stringify(kept);
    clearDraft(key);
    if (had) toast("Changes discarded", "Undo", () => { keepDraft(key, kept); openPanel(url); });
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
    // The setup guide adds one thing after another, so it stays.
    if (!panel.dispatchEvent(new Event("panel:saved", { cancelable: true }))) {
      form.dataset.clean = JSON.stringify(collect(form));
      closePanel();
      return;
    }
    panel.dataset.restore = "off"; // saved: the next page is without it
    if (saved.url === location.pathname) location.reload(); else location.assign(saved.url);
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
  }
}

// A link to something not written yet, followed without the script.
export function openLinkedForm() {
  const asked = panel && new URLSearchParams(location.search).get("new");
  if (asked) openPanel(`/docs/form?title=${encodeURIComponent(asked)}`);
}

if (panel) {
  panel.addEventListener("closing", onClosing);
  remember("panel", {
    save: () => ({ url: shown }),
    restore: (_panel, { url }) => { if (url) openPanel(url, { restoring: true }); },
  });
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
