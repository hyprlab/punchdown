/* The columns of a list that hold several names or tags: as many as fit on
 * the one line, and +N for the rest, which opens a popover with all of them. */
import { shareAmong } from "./shared-popover.js";

const pane = document.getElementById("pane");
const pop = document.getElementById("more-pop");
const widths = new WeakMap();

const partsOf = (box) => [...box.children].slice(0, -1);

// How many go on the line with +N after them. The first always does, cut short if it must be.
function fitting(sizes, room, gap) {
  let used = sizes[0];
  let count = 1;
  while (count < sizes.length && used + gap + sizes[count] <= room) used += gap + sizes[count++];
  return count;
}

function measure(box) {
  const sizes = partsOf(box).map((part) => Math.ceil(part.getBoundingClientRect().width));
  const gap = parseFloat(getComputedStyle(box).columnGap);
  const room = box.clientWidth;
  const all = fitting(sizes, room, gap) === sizes.length;
  const more = Math.ceil(box.lastElementChild.getBoundingClientRect().width);
  return { box, room, shown: all ? sizes.length : fitting(sizes, room - gap - more, gap) };
}

function show({ box, room, shown }) {
  const parts = partsOf(box);
  const more = box.lastElementChild;
  parts.forEach((part, at) => { part.hidden = at >= shown; });
  more.hidden = shown === parts.length;
  more.firstChild.data = `+${parts.length - shown}`;
  more.setAttribute("aria-label", `${box.dataset.title}: show all ${parts.length}`);
  box.classList.add("is-fitted");
  widths.set(box, room);
}

// All are laid out, then all measured, then all drawn: one layout for a whole list.
function fit(boxes) {
  const seen = boxes.filter((box) => box.clientWidth);
  for (const box of seen) {
    box.classList.remove("is-fitted");
    for (const part of box.children) part.hidden = false;
    box.lastElementChild.firstChild.data = `+${box.children.length - 1}`;
  }
  seen.map(measure).forEach(show);
}

const resized = new ResizeObserver((entries) => {
  fit(entries.map((entry) => entry.target).filter((box) => widths.get(box) !== box.clientWidth));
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
  document.fonts.ready.then(() => fit([...pane.querySelectorAll(".fit")]));
  shareAmong(pane, pop, fill);
}
