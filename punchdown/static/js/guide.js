/* The setup guide, in a window like the settings': its steps down the side,
 * and the one chosen beside them. The panel's forms and the steps of Tiles
 * (steps.js) take the step's place there, and lead back to it. */
import { api } from "../ui/js/api.js";
import { closeDialog, markRestoring } from "../ui/js/dialogs.js";
import { remember } from "../ui/js/restore.js";
import { toastError } from "../ui/js/toast.js";
import { closePanel, isOpen, load } from "./panel.js";

const byId = (id) => document.getElementById(id);
const dialog = byId("guide-modal");
const panel = byId("panel");
const home = panel?.parentElement;
let at = "", stale = false, turn = 0;

const items = () => [...dialog.querySelectorAll("[data-guide-step]")];
const addressOf = (step) => `/start/${step}`;
const stepOf = (address) => address.match(/^\/start\/(\w+)/)?.[1];
const place = (address) => items().findIndex((item) => item.dataset.guideStep === stepOf(address));

function mark() {
  const here = place(at);
  items().forEach((item, index) => {
    item.classList.toggle("is-active", index === here);
    item.classList.toggle("is-done", index < here);
    if (index === here) item.setAttribute("aria-current", "step"); else item.removeAttribute("aria-current");
  });
  const following = items()[here + 1];
  // Where the steps of Tiles or an import lead on to.
  dialog.dataset.next = following?.dataset.guideStep ?? "";
  byId("guide-back").hidden = here === 0;
  byId("guide-next").textContent = following ? "Next" : "Finish";
}

// Shows a step, or the same one again with what was added in it.
async function show(address) {
  const mine = ++turn, same = address === at, body = byId("guide-body"), down = body.scrollTop;
  let html;
  try { html = await load(address); } catch (err) { toastError(err); return; }
  if (mine !== turn) return;
  at = address;
  body.innerHTML = html;
  body.scrollTop = same ? down : 0;
  body.querySelectorAll("[data-task]").forEach((box) => { box.disabled = true; });
  byId("guide-title").textContent = body.firstElementChild.dataset.title;
  mark();
}

function go(address) {
  if (isOpen()) closePanel();
  // What Tiles or an import brought is on none of what is drawn yet.
  if (dialog.querySelector("[data-stale]")) { at = address; location.reload(); return; }
  dialog.dispatchEvent(new CustomEvent("settings:pane"));
  show(address).then(() => { if (dialog.open) byId("guide-title").focus({ preventScroll: true }); });
}

function open(address, { restoring = false } = {}) {
  if (!dialog || dialog.open) return;
  const settings = byId("settings-modal");
  if (settings.open) closeDialog(settings);
  if (isOpen() && !restoring) closePanel();
  byId("guide-body").after(panel);
  if (restoring) markRestoring(dialog);
  dialog.showModal();
  at = stepOf(address) && place(address) >= 0 ? address : addressOf(items()[0].dataset.guideStep);
  mark();
  go(at);
}

function onward(by) {
  const item = items()[place(at) + by];
  if (item) go(addressOf(item.dataset.guideStep)); else end("/");
}

// Out of the sidebar. to: the page it ends on, if not the one behind it.
async function end(to) {
  try { await api("/start"); } catch (err) { toastError(err); return; }
  closeDialog(dialog);
  if (to) location.assign(to); else location.reload();
}

function onClick(event) {
  const { target } = event, item = target.closest("[data-guide-step]"), shown = target.closest("[data-guide-show]");
  if (item) go(addressOf(item.dataset.guideStep));
  else if (shown) show(shown.dataset.guideShow);
  else if (target.closest("[data-guide-end]")) end();
  // A cross in here is the window's, whatever it is on.
  else if (target.closest(".panel-head [data-panel-close]:not(.panel-back), .steps-panel [data-close]")) {
    event.stopPropagation();
    closeDialog(dialog);
  }
}

/* An address that opens it: /?guide=hardware. The address goes back to the
 * page's own, so a reload is left to what restore.js remembers. */
export function openLinkedGuide() {
  const here = new URL(location.href), step = here.searchParams.get("guide");
  if (step === null) return;
  here.searchParams.delete("guide");
  history.replaceState(history.state, "", here);
  open(addressOf(step));
}

document.addEventListener("click", ({ target }) => { if (target.closest("[data-guide]")) open(""); });

if (dialog) {
  dialog.addEventListener("click", onClick, true);
  byId("guide-back").addEventListener("click", () => onward(-1));
  byId("guide-next").addEventListener("click", () => onward(1));
  // Escape leaves the form first. Capture, so it is before the window's own.
  dialog.addEventListener("cancel", (event) => {
    if (event.target !== dialog || !isOpen()) return;
    event.preventDefault();
    closePanel();
  }, true);
  panel.addEventListener("panel:saved", (event) => {
    if (!dialog.open) return;
    event.preventDefault();
    stale = true;
    show(at);
  });
  dialog.addEventListener("close", () => {
    if (isOpen()) closePanel();
    home.append(panel);
    // The page behind was drawn before what is new.
    if (stale || dialog.querySelector("[data-stale]")) location.reload();
  });
  remember("guide-modal", {
    save: () => ({ at }),
    restore: (_dialog, state) => open(state.at ?? "", { restoring: true }),
  });
}
