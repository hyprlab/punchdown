/* What takes the place of a settings section and goes one step at a time, with
 * the rail beside it as ever: importing a spreadsheet (csv-import.js),
 * matching with Tiles (tiles-wizard.js). Its markup is
 * partials/step_panel.html. */
import { setBusy } from "../ui/js/api.js";
import { formError } from "../ui/js/dom.js";
import { toastError } from "../ui/js/toast.js";

const byId = (id) => document.getElementById(id);

export class Stepper {
  /* steps: their names in order; the last only has something to see.
   * skipped(step): whether it is left out. next(step): what the button says,
   * what it says while it works, and whether it is ready. forward and back:
   * what the two buttons do at each step; back answers with the step. */
  constructor({ prefix, opener, steps, skipped = () => false, next, forward, back }) {
    Object.assign(this, { prefix, opener, steps, skipped, next, forward, back, at: steps[0], stale: false });
    this.modal = byId("settings-modal");
    this.slide = byId(`${prefix}-panel`);
    this.button = this.part("next");
    this.modal.querySelector(".settings-main").append(this.slide); // beside the panes, not inside one
    this.listen();
  }

  part(name) { return byId(`${this.prefix}-${name}`); }

  listen() {
    this.part("return").addEventListener("click", () => this.leave());
    // Choosing a section in the rail shows it. The steps stay where they were.
    this.modal.addEventListener("settings:pane", () => { this.slide.hidden = true; });
    // Escape goes back to the section first. On the document, so it is before the window's own.
    document.addEventListener("cancel", (event) => {
      if (event.target !== this.modal || this.slide.hidden) return;
      event.preventDefault();
      event.stopPropagation();
      this.leave();
    }, true);
    // The page behind was drawn before what is new.
    this.modal.addEventListener("close", () => { if (this.stale) location.reload(); });
    this.button.addEventListener("click", () => this.forward[this.at]());
    this.part("back").addEventListener("click", () => this.go(this.back[this.at]()));
  }

  open(step) {
    this.slide.hidden = false;
    this.go(step || this.at);
  }

  // Back to the section, which was drawn before what the last step made.
  leave() {
    if (this.stale && this.at === this.steps.at(-1)) { location.reload(); return; }
    this.slide.hidden = true;
    this.opener.focus();
  }

  relabel() {
    this.slide.querySelectorAll("[data-for]").forEach((part) => this.mark(part));
    const { label, busy = "Reading…", ready = true } = this.next(this.at);
    this.button.querySelector(".btn-label").textContent = label;
    this.button.querySelector(".btn-busy").textContent = busy;
    this.button.disabled = !ready;
  }

  go(step) {
    const last = step === this.steps.at(-1);
    this.at = step;
    this.slide.querySelectorAll("[data-step]").forEach((part) => { part.hidden = part.dataset.step !== step; });
    this.relabel();
    this.button.hidden = last;
    this.part("back").hidden = !this.back[step];
    if (!last) this.part("see").hidden = true;
    this.fail("");
    this.slide.querySelector(".steps-body").scrollTop = 0;
    this.slide.querySelector(`[data-step="${step}"] .import-title`).focus({ preventScroll: true });
  }

  // One of the steps' names at the top.
  mark(part) {
    const place = this.steps.indexOf(part.dataset.for) - this.steps.indexOf(this.at);
    part.classList.toggle("is-done", place < 0);
    if (place) part.removeAttribute("aria-current"); else part.setAttribute("aria-current", "step");
    part.hidden = this.skipped(part.dataset.for);
  }

  fail(text) { formError(this.part("error"), text); }

  // Work the button waits for. What it answers with is the step to go to.
  async busily(work) {
    this.fail("");
    setBusy(this.button, true);
    let step = null;
    try {
      step = await work();
    } catch (err) {
      this.fail(err.message);
      if (!this.modal.open) toastError(err);
    }
    setBusy(this.button, false);
    if (step) this.go(step); else this.relabel();
  }
}
