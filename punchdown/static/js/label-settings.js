/* Settings > Asset tags: how they are numbered, and on the labels whose
 * equipment it is, and the logo. */
import { api } from "../ui/js/api.js";
import { formError } from "../ui/js/dom.js";
import { toast, toastError } from "../ui/js/toast.js";
import { sendFile } from "./files.js";

const owner = document.getElementById("label-owner");
const file = document.getElementById("label-logo");

const scheme = document.getElementById("tag-scheme");
// One save after another, so an older one is never the last to arrive.
let numbering = Promise.resolve();
scheme?.addEventListener("change", () => {
  const typed = Object.fromEntries([...scheme.querySelectorAll("[data-scheme]")].map((input) => [input.dataset.scheme, input.value]));
  const wanted = { ...typed, next: parseInt(typed.next, 10), digits: parseInt(typed.digits, 10) };
  numbering = numbering.then(() => api("/labels/numbering", wanted)).then((saved) => {
    document.getElementById("tag-next").textContent = saved.next;
    toast("Numbering saved");
  }).catch(toastError);
});

owner?.addEventListener("change", () => {
  api("/labels/owner", { owner: owner.value }).then(() => toast("Name saved")).catch(toastError);
});
file?.addEventListener("change", () => {
  const problem = document.getElementById("label-error");
  formError(problem);
  sendFile("/labels/logo", file.files[0]).then(() => location.reload()).catch((err) => formError(problem, err.message));
  file.value = "";
});
document.getElementById("label-logo-remove")?.addEventListener("click", () => {
  api("/labels/logo/remove").then(() => location.reload()).catch(toastError);
});
