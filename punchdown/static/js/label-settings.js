/* Settings > Labels: whose equipment it is, and the logo. */
import { api } from "../ui/js/api.js";
import { formError } from "../ui/js/dom.js";
import { toast, toastError } from "../ui/js/toast.js";
import { sendFile } from "./files.js";

const owner = document.getElementById("label-owner");
const file = document.getElementById("label-logo");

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
