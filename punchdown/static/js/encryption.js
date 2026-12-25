/* Settings > Encryption: downloading the passwords' key, which asks who it is
 * again, and putting a copy back. */
import { api } from "../ui/js/api.js";
import { formError } from "../ui/js/dom.js";
import { reloadWith, toast } from "../ui/js/toast.js";

const form = document.getElementById("key-form");
const copy = document.getElementById("key-copy");
const buttons = [...document.querySelectorAll("[data-key-open]")];

// One form at a time; null closes both.
function show(id) {
  buttons.forEach((button) => {
    const mine = document.getElementById(button.dataset.keyOpen);
    mine.hidden = button.dataset.keyOpen !== id || !mine.hidden;
    button.setAttribute("aria-expanded", String(!mine.hidden));
    mine.reset();
    formError(mine.querySelector(".form-error"));
    if (!mine.hidden) mine.querySelector("input[type=password]").focus();
  });
}

buttons.forEach((button) => button.addEventListener("click", () => show(button.dataset.keyOpen)));

function save(name, text) {
  const link = document.createElement("a");
  link.href = URL.createObjectURL(new Blob([text], { type: "text/plain" }));
  link.download = name;
  link.click();
  setTimeout(() => URL.revokeObjectURL(link.href), 10000);
}

copy?.addEventListener("submit", (event) => {
  event.preventDefault();
  api("/admin/key/copy", { password: copy.elements.password.value })
    .then(({ name, key }) => {
      save(name, `${key}\n`);
      show(null);
      toast("Key downloaded. Keep it apart from the backups.");
    })
    .catch((err) => { copy.elements.password.select(); formError(copy.querySelector(".form-error"), err.message); });
});

document.getElementById("key-file")?.addEventListener("change", async ({ target }) => {
  const [file] = target.files;
  // A key is one short line; any other file isn't read.
  if (file) form.elements.key.value = file.size < 200 ? (await file.text()).trim() : "";
});

form?.addEventListener("submit", (event) => {
  event.preventDefault();
  api("/admin/key", { key: form.elements.key.value })
    .then(({ unread }) => reloadWith(unread ? "The key is back, but some passwords need another one" : "The key is back"))
    .catch((err) => formError(form.querySelector(".form-error"), err.message));
});
