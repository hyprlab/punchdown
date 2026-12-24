/* Reading a document: ticking its checkboxes, which saves them in its text,
 * and marking in "On this page" the part being read. */
import { api } from "../ui/js/api.js";
import { toastError } from "../ui/js/toast.js";

const prose = document.getElementById("prose");
const record = prose?.closest("[data-version]");

function tick(box) {
  const boxes = [...prose.querySelectorAll("[data-task]")];
  // One at a time: each save is a new version.
  boxes.forEach((other) => { other.disabled = true; });
  api(prose.dataset.tasks, { line: Number(box.dataset.task), done: box.checked, version: Number(record.dataset.version) })
    .then(({ version }) => { record.dataset.version = version; })
    .catch((err) => { box.checked = !box.checked; toastError(err); })
    .finally(() => boxes.forEach((other) => { other.disabled = false; }));
}

function followHeadings() {
  const links = new Map([...document.querySelectorAll(".toc-link")].map((link) => [link.hash.slice(1), link]));
  const headings = [...links.keys()].map((id) => document.getElementById(id)).filter(Boolean);
  if (!headings.length) return;
  const mark = () => {
    const line = 110;
    const here = headings.filter((heading) => heading.getBoundingClientRect().top < line).at(-1) || headings[0];
    links.forEach((link, id) => link.classList.toggle("is-here", id === here.id));
  };
  window.addEventListener("scroll", mark, { passive: true });
  mark();
}

if (prose) {
  if (prose.dataset.tasks) prose.addEventListener("change", (event) => { if (event.target.matches("[data-task]")) tick(event.target); });
  else prose.querySelectorAll("[data-task]").forEach((box) => { box.disabled = true; });
  followHeadings();
}
document.querySelectorAll(".prose--notes [data-task]").forEach((box) => { box.disabled = true; });
