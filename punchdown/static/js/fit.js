/* The columns of a list that hold several names or tags: as many as fit on
 * the one line, and +N for the rest, which opens a popover with all of them. */
import { shareAmong } from "./shared-popover.js";

const pane = document.getElementById("pane");
const pop = document.getElementById("more-pop");
const measured = new WeakMap(); // the widths in a column, whatever room it has

const partsOf = (box) => [...box.children].slice(0, -1);
const widthOf = (part) => Math.ceil(part.getBoundingClientRect().width);

// How many go on the line with +N after them. The first always does, cut short if it must be.
function fitting(sizes, room, gap) {
  let used = sizes[0];
  let count = 1;
  while (count < sizes.length && used + gap + sizes[count] <= room) used += gap + sizes[count++];
  return count;
}

// All are laid out, then all measured: one layout for a whole list.
function measure(boxes) {
  for (const box of boxes) {
    box.classList.remove("is-fitted");
    for (const part of box.children) part.hidden = false;
    box.lastElementChild.firstChild.data = `+${box.children.length - 1}`;
  }
  for (const box of boxes) {
    measured.set(box, {
      sizes: partsOf(box).map(widthOf),
      more: widthOf(box.lastElementChild),
      gap: parseFloat(getComputedStyle(box).columnGap),
    });
  }
}

function show(box, room) {
  const { sizes, more, gap } = measured.get(box);
  const all = fitting(sizes, room, gap) === sizes.length;
  const shown = all ? sizes.length : fitting(sizes, room - gap - more, gap);
  const button = box.lastElementChild;
  partsOf(box).forEach((part, at) => { part.hidden = at >= shown; });
  button.hidden = all;
  button.firstChild.data = `+${sizes.length - shown}`;
  button.setAttribute("aria-label", `${box.dataset.title}: show all ${sizes.length}`);
  box.classList.add("is-fitted");
}

// While the panel slides this runs for every frame, so only what is new is measured.
const resized = new ResizeObserver((entries) => {
  const seen = entries.filter((entry) => entry.contentRect.width);
  measure(seen.map((entry) => entry.target).filter((box) => !measured.has(box)));
  for (const { target, contentRect } of seen) show(target, contentRect.width);
});

// Rows come and go: more of the list, another page of it, a saved record.
function watch() {
  for (const box of pane.querySelectorAll(".fit:not(.is-fitted)")) resized.observe(box);
}

function fill(button) {
  const box = button.closest(".fit");
  pop.querySelector(".popover-title").textContent = box.dataset.title;
  const parts = partsOf(box).map((part) => part.cloneNode(true));
  for (const part of parts) part.hidden = false;
  pop.querySelector(".more-list").replaceChildren(...parts);
}

if (pane && pop) {
  watch();
  new MutationObserver(watch).observe(pane, { childList: true, subtree: true });
  // The names are wider or narrower once their font is there.
  document.fonts.ready.then(() => {
    const seen = [...pane.querySelectorAll(".fit")].filter((box) => box.clientWidth);
    measure(seen);
    seen.map((box) => [box, box.clientWidth]).forEach(([box, room]) => show(box, room));
  });
  shareAmong(pane, pop, fill);
}
