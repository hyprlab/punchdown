/* What takes the place of a settings section and goes one step at a time, with
 * the rail beside it as ever: importing a spreadsheet (csv-import.js),
 * matching with Tiles (tiles-wizard.js). Its markup is
 * partials/step_panel.html. A button with data-steps="<prefix>" has it in the
 * page instead, in #steps-here: the setup guide does. */
import { setBusy } from "../ui/js/api.js";
import { formError } from "../ui/js/dom.js";
import { toastError } from "../ui/js/toast.js";

const byId = (id) => document.getElementById(id);

export class Stepper {
  /* steps: their names in order; the last only has something to see.
   * skipped(step): whether it is left out. next(step): what the button says,
   * what it says while it works, and whether it is ready. forward and back:
   * what the two buttons do at each step; back answers with the step.
   * begin: what opens it at the right one, once it is in its place. */
  constructor({ prefix, opener, steps, skipped = () => false, next, forward, back, begin }) {
    Object.assign(this, { prefix, opener, steps, skipped, next, forward, back, begin, at: steps[0], stale: false });
    this.modal = byId("settings-modal");
    this.section = this.modal.querySelector(".settings-main");
    this.slide = byId(`${prefix}-panel`);
    this.button = this.part("next");
    this.section.append(this.slide); // beside the panes, not inside one
    this.listen();
    [opener, ...document.querySelectorAll(`[data-steps="${prefix}"]`)].forEach((button) => {
      button.addEventListener("click", () => { this.move(button); this.begin(); });
    });
  }

  part(name) { return byId(`${this.prefix}-${name}`); }

  get inWindow() { return this.section.contains(this.slide); }

  // Whether it is still there to say how something went.
  get inView() { return this.inWindow ? this.modal.open : !this.slide.hidden; }

  // To where it was asked for.
  move(button) {
    this.from = button;
    const back = this.part("return");
    this.backTo ??= { ariaLabel: back.ariaLabel, title: back.title };
    const place = button === this.opener ? this.section : byId("steps-here");
    if (this.slide.parentElement !== place) place.append(this.slide);
    Object.assign(back, this.inWindow ? this.backTo : { ariaLabel: "Back to the guide", title: "Back to the guide" });
  }

  listen() {
    this.part("return").addEventListener("click", () => this.leave());
    // Choosing a section in the rail shows it. The steps stay where they were.
    this.modal.addEventListener("settings:pane", () => { if (this.inWindow) this.slide.hidden = true; });
    // Escape goes back to the section first. On the document, so it is before the window's own.
    document.addEventListener("cancel", (event) => {
      if (event.target !== this.modal || this.slide.hidden || !this.inWindow) return;
      event.preventDefault();
      event.stopPropagation();
      this.leave();
    }, true);
    // The page behind was drawn before what is new.
    this.modal.addEventListener("close", () => { if (this.stale && this.inWindow) location.reload(); });
    this.button.addEventListener("click", () => this.forward[this.at]());
    this.part("back").addEventListener("click", () => this.go(this.back[this.at]()));
  }

  open(step) {
    this.slide.hidden = false;
    this.go(step || this.at);
  }

  // Back to the section or the page, which was drawn before what the steps made.
  leave() {
    if (this.stale && (!this.inWindow || this.at === this.steps.at(-1))) { location.reload(); return; }
    this.slide.hidden = true;
    this.from.focus();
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
    else if (!this.inWindow) this.carryOn();
    this.fail("");
    this.slide.querySelector(".steps-body").scrollTop = 0;
    if (!this.inWindow) window.scrollTo(0, 0);
    this.slide.querySelector(`[data-step="${step}"] .import-title`).focus({ preventScroll: true });
  }

  // From the page it is in, its end leads on rather than to what it made.
  carryOn() {
    const see = this.part("see");
    Object.assign(see, { href: byId("steps-here").dataset.next, textContent: "Continue", hidden: false });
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
      if (!this.inView) toastError(err);
    }
    setBusy(this.button, false);
    if (step) this.go(step); else this.relabel();
  }
}
