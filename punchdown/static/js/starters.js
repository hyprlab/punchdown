/* What a new document starts from: a blank page or one of the starters, to go
 * between at any time. What was written in one is kept under it, in the form
 * and so in its draft, and is there again on the way back. */
import { toast } from "../ui/js/toast.js";

class Starters {
  constructor(box, store, flow) {
    Object.assign(this, { store, flow, last: flow.store.value });
    this.buttons = new Map([...box.querySelectorAll("[data-starter]")].map((button) => [button.textContent.trim(), button]));
    [this.blank] = this.buttons.keys();
    Object.assign(this, store.value ? JSON.parse(store.value) : { at: this.blank, kept: {} });
  }

  fresh(name) { return this.buttons.get(name).dataset.starter; }

  textOf(name) { return this.kept[name] ?? this.fresh(name); }

  show() {
    const { at, kept } = this;
    for (const [name, button] of this.buttons) {
      button.classList.toggle("is-active", name === at);
      button.setAttribute("aria-pressed", String(name === at));
      button.classList.toggle("is-kept", name in kept);
      button.title = name in kept ? "Has what you wrote" : "";
    }
    this.store.value = at === this.blank && !Object.keys(kept).length ? "" : JSON.stringify({ at, kept });
  }

  // text: what the one that is left had in it.
  turnTo(name, text) {
    if (text.trim() && text !== this.fresh(this.at)) this.kept[this.at] = text;
    const next = this.textOf(name);
    delete this.kept[name];
    this.at = name;
    return next;
  }

  // A step back or forward can lead to another one's text, and an emptied page is a blank one.
  follow() {
    const text = this.flow.store.value;
    const other = text === this.fresh(this.at) ? null
      : [...this.buttons.keys()].find((name) => name !== this.at && this.textOf(name) === text);
    if (other) this.turnTo(other, text.trim() ? this.last : "");
    this.last = text;
    this.show();
  }

  // From its first line, and with the buttons where they are.
  write(text) {
    const form = this.flow.el.closest(".sidepanel-body"), down = form.scrollTop;
    this.flow.write(text);
    this.flow.el.scrollTop = 0;
    form.scrollTop = down;
  }

  choose(name) {
    const { at: from, flow } = this;
    const text = flow.store.value;
    if (name === from && (text.trim() || name === this.blank)) return;
    this.last = this.turnTo(name, text);
    this.write(this.last);
    if (from in this.kept) toast(`Your text is kept under “${from}”`, "Go back", () => { if (flow.el.isConnected) this.choose(from); });
  }
}

export function setUpStarters(form, flow) {
  const box = form.querySelector("#starters");
  if (!box) return;
  const starters = new Starters(box, form.elements.starter, flow);
  box.addEventListener("click", (event) => {
    const button = event.target.closest("[data-starter]");
    if (button) starters.choose(button.textContent.trim());
  });
  form.addEventListener("input", () => starters.follow());
  starters.follow();
}
