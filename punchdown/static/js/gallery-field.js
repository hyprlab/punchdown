/* The photos of a document in its form: any number at once, chosen or
 * dropped, and put in order by dragging or with the arrow keys. */
import { toastError } from "../ui/js/toast.js";
import { sendFile, smallOf } from "./files.js";
import { addRow, rowsIn } from "./forms.js";

const said = (field) => field.dispatchEvent(new Event("input", { bubbles: true }));

// After a draft filled the rows in.
export function showGallery(field) {
  for (const row of field.querySelectorAll("[data-row]")) {
    const url = row.querySelector("input").value;
    if (url && !row.querySelector("img").src) row.querySelector("img").src = smallOf(url);
  }
}

// Each has its place from the start, so they stay in the order they were chosen in.
async function send(field, files) {
  const list = field.querySelector("[data-rows]");
  const rows = files.map((file) => {
    const row = addRow(list);
    row.classList.add("is-sending");
    return [row, file];
  });
  list.scrollLeft = list.scrollWidth;
  for (const [row, file] of rows) {
    try {
      row.querySelector("input").value = (await sendFile("/files/photo", file)).url;
      row.classList.remove("is-sending");
      showGallery(field);
      said(field);
    } catch (problem) {
      row.remove();
      toastError(problem);
    }
  }
}

function remove(field, row) {
  (row.nextElementSibling?.matches("[data-row]") ? row.nextElementSibling : field.querySelector(".gallery-more")).focus();
  row.remove();
  said(field);
}

function onKey(field, event) {
  const row = event.target.closest("[data-row]");
  const way = { ArrowLeft: -1, ArrowUp: -1, ArrowRight: 1, ArrowDown: 1 }[event.key];
  if (!row || (!way && !["Delete", "Backspace"].includes(event.key))) return;
  event.preventDefault();
  if (!way) { remove(field, row); return; }
  const rows = rowsIn(row.parentElement);
  const other = rows[rows.indexOf(row) + way];
  if (!other) return;
  if (way > 0) other.after(row); else other.before(row);
  row.focus();
  said(field);
}

function setUpDragging(field) {
  let held = null;
  field.addEventListener("dragstart", (event) => {
    held = event.target.closest("[data-row]");
    held?.classList.add("is-held");
    event.dataTransfer.effectAllowed = "move";
  });
  field.addEventListener("dragover", (event) => {
    const over = event.target.closest("[data-row]");
    if (!held && ![...event.dataTransfer.types].includes("Files")) return;
    event.preventDefault();
    if (!held || !over || over === held) return;
    const { left, width } = over.getBoundingClientRect();
    if (event.clientX > left + width / 2) over.after(held); else over.before(held);
  });
  field.addEventListener("dragend", () => {
    held?.classList.remove("is-held");
    held = null;
    said(field);
  });
  field.addEventListener("drop", (event) => {
    event.preventDefault();
    if (!held) send(field, [...event.dataTransfer.files]);
  });
}

export function setUpGallery(field) {
  const chooser = field.querySelector("input[type=file]");
  field.addEventListener("click", ({ target }) => {
    if (target.closest(".gallery-more")) chooser.click();
    else if (target.closest(".gallery-remove")) remove(field, target.closest("[data-row]"));
  });
  chooser.addEventListener("change", () => { send(field, [...chooser.files]); chooser.value = ""; });
  field.addEventListener("keydown", (event) => onKey(field, event));
  setUpDragging(field);
}

// The addresses of what is there.
export const photosIn = (field) => [...field.querySelectorAll('[data-name="url"]')].map((input) => input.value).filter(Boolean);
