/* The hardware and software form: choosing a kind, rows one adds, and showing
 * a password being typed. */
import { setUpChoices } from "./choices.js";
import { setUpEditor } from "./editor.js";
import { addRow, rowsIn } from "./forms.js";
import { setUpHostname } from "./hostname.js";
import { onForm, openPanel } from "./panel.js";
import { setUpPictures } from "./picture-fields.js";

// The port after the last one, or the address.
function countOn(before, row) {
  const at = row.querySelector("[data-next]");
  if (!at) return;
  const last = before?.querySelector("[data-next]").value ?? "0";
  at.value = last.replace(/\d+$/, (number) => Number(number) + 1);
}

function onRowClick(form, event) {
  const button = event.target.closest("button");
  const list = event.target.closest("[data-rows]");
  if (!button || !list) return;
  if (button.matches("[data-row-add]")) {
    const before = rowsIn(list).at(-1);
    const row = addRow(list);
    countOn(before, row);
    row.querySelector("input:not([type=hidden], [data-next]), .choice button").focus();
  } else if (button.matches("[data-row-remove]")) {
    button.closest("[data-row]").remove();
    form.dispatchEvent(new Event("input", { bubbles: true }));
    rowsIn(list).at(-1)?.querySelector("input:not([type=hidden]), .choice button").focus();
  } else if (button.matches("[data-secret-show]")) {
    const input = button.parentElement.querySelector("input");
    input.type = input.type === "password" ? "text" : "password";
  }
}

onForm("asset", (form) => {
  setUpChoices(form);
  setUpPictures(form);
  setUpHostname(form);
  form.querySelectorAll("textarea[data-editor]").forEach(setUpEditor);
  form.addEventListener("click", (event) => onRowClick(form, event));
  const kind = form.querySelector("[data-change-kind]");
  // The server renders the other kind's form with what carries over.
  kind?.addEventListener("change", () => openPanel(`${kind.dataset.changeKind}?kind=${kind.value}`));
});

onForm("kinds", (body) => {
  const filter = body.querySelector("#kind-filter");
  const buttons = [...body.querySelectorAll(".kind")];
  const shown = () => buttons.filter((button) => !button.hidden);
  filter.addEventListener("input", () => {
    const words = filter.value.toLowerCase().split(/\s+/);
    buttons.forEach((button) => { button.hidden = !words.every((word) => button.dataset.words.includes(word)); });
    body.querySelectorAll(".kinds").forEach((group) => { group.hidden = !group.querySelector(".kind:not([hidden])"); });
    body.querySelector("#kind-none").hidden = shown().length > 0;
  });
  filter.addEventListener("keydown", (event) => {
    if (event.key === "Enter") shown()[0]?.click();
  });
});
