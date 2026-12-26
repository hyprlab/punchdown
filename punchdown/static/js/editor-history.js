/* What was typed, to take back and to bring back: the browser keeps it for
 * one field at a time, and a text with tables in it has many. */
const PAUSE = 700; // ms after which typing is a step of its own
const MOST = 200;

export class History {
  constructor(value, place) {
    this.steps = [{ value, place }];
    this.at = 0;
  }

  // kind: what sort of typing it is, which goes together, or null for a step by itself.
  add(value, place, kind = null) {
    const now = this.steps[this.at];
    if (value === now.value) { now.place = place; return; }
    this.steps.length = this.at + 1;
    const step = { value, place, kind, time: Date.now() };
    if (kind && kind === now.kind && step.time - now.time < PAUSE) this.steps[this.at] = step;
    else this.steps.push(step);
    if (this.steps.length > MOST) this.steps.shift();
    this.at = this.steps.length - 1;
  }

  move(by) {
    if (!this.steps[this.at + by]) return null;
    this.at += by;
    this.steps[this.at].kind = null;
    return this.steps[this.at];
  }
}
