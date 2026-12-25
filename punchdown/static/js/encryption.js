/* Settings > Encryption: putting back a copy of the passwords' key. */
import { api } from "../ui/js/api.js";
import { formError } from "../ui/js/dom.js";
import { reloadWith } from "../ui/js/toast.js";

const open = document.getElementById("key-open");
const form = document.getElementById("key-form");

open?.addEventListener("click", () => {
  form.hidden = !form.hidden;
  open.setAttribute("aria-expanded", String(!form.hidden));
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
