/* A picture in a frame, to look at closely: the wheel, a pinch, a click or a
 * double tap makes it larger where one points, and dragging moves it. At its
 * whole size a drag to the side is a swipe. */
const STEP = 1.6;
const SWIPE = 60; // px to the side
const STILL = 6; // px a press may move and still be a click
const TAPS = 320; // ms between the two of a double tap

// Moved no further than its edges: size as drawn, and where its center is without being moved.
const clamp = (value, size, center, room) => (size <= room ? 0 : Math.min(size / 2 - center, Math.max(room - size / 2 - center, value)));
const apart = ([a, b]) => Math.hypot(a.x - b.x, a.y - b.y);
const middle = (points) => ({ x: points.reduce((sum, p) => sum + p.x, 0) / points.length, y: points.reduce((sum, p) => sum + p.y, 0) / points.length });

export class Zoom {
  // changed(scale, most) after each change; swiped(way) for the next (1) or the one before (-1); away() for a click beside it.
  constructor(frame, img, { changed, swiped, away }) {
    Object.assign(this, { frame, img, changed, swiped, away, scale: 1, x: 0, y: 0, tapped: 0 });
    this.down = new Map(); // the pointers on it
    frame.addEventListener("wheel", (event) => {
      event.preventDefault();
      const pixels = event.deltaY * (event.deltaMode ? 30 : 1); // Firefox counts a wheel in lines
      this.to(this.scale * Math.exp(-pixels / 400), this.from(event), false);
    }, { passive: false });
    frame.addEventListener("pointerdown", (event) => this.press(event));
    frame.addEventListener("pointermove", (event) => this.move(event));
    frame.addEventListener("pointerup", (event) => this.lift(event));
    frame.addEventListener("pointercancel", (event) => this.down.delete(event.pointerId));
    img.addEventListener("load", () => this.whole(false));
    window.addEventListener("resize", () => this.to(this.scale, undefined, false));
  }

  // At its largest a pixel of the photo is two of the screen's, or it is three times as large as the frame has it.
  get most() { return Math.max(3, (this.img.naturalWidth / (this.img.offsetWidth || 1)) * 2); }

  // Where the middle of the photo is in the frame, before it is moved.
  get center() {
    const { offsetLeft, offsetTop, offsetWidth, offsetHeight } = this.img;
    return { x: offsetLeft + offsetWidth / 2, y: offsetTop + offsetHeight / 2 };
  }

  // A place in the window, from there.
  from({ clientX, clientY }) {
    const { left, top } = this.frame.getBoundingClientRect();
    return { x: clientX - left - this.center.x, y: clientY - top - this.center.y };
  }

  // at: what stays where it is while the rest grows around it.
  to(scale, at = { x: 0, y: 0 }, smooth = true) {
    const next = Math.max(1, Math.min(this.most, scale));
    const by = next / this.scale;
    this.scale = next;
    this.put(at.x - (at.x - this.x) * by, at.y - (at.y - this.y) * by, smooth);
    this.changed(next, this.most);
  }

  put(x, y, smooth = false) {
    const { img, frame, scale, center } = this;
    this.x = clamp(x, img.offsetWidth * scale, center.x, frame.clientWidth);
    this.y = clamp(y, img.offsetHeight * scale, center.y, frame.clientHeight);
    img.classList.toggle("is-smooth", smooth);
    img.style.transform = `translate(${this.x}px, ${this.y}px) scale(${scale})`;
    frame.classList.toggle("is-zoomed", scale > 1);
  }

  step(way) { this.to(this.scale * STEP ** way); }

  whole(smooth = true) { this.to(1, undefined, smooth); }

  press(event) {
    if (event.button) return;
    event.preventDefault();
    this.frame.setPointerCapture(event.pointerId);
    this.down.set(event.pointerId, this.from(event));
    this.start = this.down.size === 1 ? { ...this.from(event), px: this.x, py: this.y, on: event.target === this.img } : null;
  }

  move(event) {
    if (!this.down.has(event.pointerId)) return;
    const before = [...this.down.values()];
    this.down.set(event.pointerId, this.from(event));
    const now = [...this.down.values()];
    if (now.length === 2) {
      const [was, is] = [middle(before), middle(now)];
      this.put(this.x + is.x - was.x, this.y + is.y - was.y);
      this.to(this.scale * (apart(now) / (apart(before) || 1)), is, false);
    } else if (this.start && this.scale > 1) {
      this.put(this.start.px + now[0].x - this.start.x, this.start.py + now[0].y - this.start.y);
    }
  }

  lift(event) {
    if (!this.down.delete(event.pointerId) || !this.start) return;
    const { start } = this;
    this.start = null;
    const at = this.from(event);
    const side = at.x - start.x;
    if (Math.hypot(side, at.y - start.y) < STILL) this.click(at, start.on, event);
    else if (this.scale === 1 && Math.abs(side) > SWIPE && Math.abs(side) > Math.abs(at.y - start.y)) this.swiped(side < 0 ? 1 : -1);
  }

  // On the photo it goes closer, or back; a finger has to do it twice. Beside it is out.
  click(at, onPhoto, { pointerType, timeStamp }) {
    if (!onPhoto) { this.away(); return; }
    const second = timeStamp - this.tapped < TAPS;
    this.tapped = second ? 0 : timeStamp;
    if (pointerType === "touch" && !second) return;
    if (this.scale > 1) this.whole();
    else this.to(Math.max(2, this.most / 2), at);
  }
}
