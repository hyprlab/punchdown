/* Settings > Tags: every tag, to rename where it stands, join or remove, and
 * new ones to pick from later. */
import { api } from "../ui/js/api.js";
import { ask } from "../ui/js/ask.js";
import { formError } from "../ui/js/dom.js";
import { reloadWith, toastError } from "../ui/js/toast.js";
import { tagName } from "./chips.js";
import { removeTag } from "./tags.js";

const add = document.getElementById("tag-new");
const list = document.getElementById("tag-list");
const rows = () => [...list.querySelectorAll("[data-tag]")];

add?.addEventListener("submit", (event) => {
  event.preventDefault();
  api("/tags", { name: add.elements.name.value })
    .then(({ name }) => reloadWith(`Added #${name}`))
    .catch((err) => formError(document.getElementById("tag-new-error"), err.message));
});

document.getElementById("tag-find")?.addEventListener("input", ({ target }) => {
  const words = tagName(target.value);
  rows().forEach((row) => { row.hidden = !row.dataset.tag.includes(words); });
});

async function rename(row, input) {
  const { tag } = row.dataset;
  const wanted = tagName(input.value);
  if (!wanted || wanted === tag) { input.value = tag; return; }
  const joins = rows().some((other) => other.dataset.tag === wanted);
  const yes = !joins || await ask({
    title: `Join #${tag} and #${wanted}?`,
    text: `Everything tagged ${tag} will be tagged ${wanted}. This can't be undone.`,
    action: "Join them",
  });
  if (!yes) { input.value = tag; return; }
  api("/tags/rename", { name: tag, new: wanted })
    .then(({ name }) => reloadWith(joins ? `Joined with #${name}` : `Renamed to #${name}`))
    .catch((err) => { input.value = tag; toastError(err); });
}

list?.addEventListener("change", ({ target }) => rename(target.closest("[data-tag]"), target));
list?.addEventListener("keydown", (event) => {
  if (!event.target.matches(".tag-name")) return;
  if (event.key === "Enter") {
    event.preventDefault(); // or the same press answers the question it opens
    event.target.blur();
  }
  if (event.key !== "Escape") return;
  event.stopPropagation();
  event.preventDefault(); // only this, not the window
  event.target.value = event.target.closest("[data-tag]").dataset.tag;
  event.target.blur();
});
list?.addEventListener("click", ({ target }) => {
  if (!target.closest("[data-tag-remove]")) return;
  const { tag } = target.closest("[data-tag]").dataset;
  removeTag(tag, () => reloadWith(`Removed #${tag}`));
});
