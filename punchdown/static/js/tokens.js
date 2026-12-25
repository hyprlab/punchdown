/* Settings > API tokens: making one, shown this once, and revoking them. */
import { api } from "../ui/js/api.js";
import { ask } from "../ui/js/ask.js";
import { formError } from "../ui/js/dom.js";
import { reloadWith, toastError } from "../ui/js/toast.js";

const form = document.getElementById("token-new");
const made = document.getElementById("token-made");
let shown = false;

form?.addEventListener("submit", (event) => {
  event.preventDefault();
  const problem = form.querySelector(".form-error");
  formError(problem);
  api("/account/tokens", { name: form.elements.name.value, write: form.elements.write?.value === "1" })
    .then(({ token }) => {
      made.hidden = false;
      shown = true;
      document.getElementById("token-text").textContent = token;
      made.querySelector("[data-copy]").dataset.copy = token;
      document.querySelectorAll("[data-token-here]").forEach((place) => { place.textContent = token; });
      form.hidden = true;
      made.scrollIntoView({ block: "nearest" });
    })
    .catch((err) => formError(problem, err.message));
});

// The list has the new one after a reload, which would take the token away.
document.getElementById("settings-modal")?.addEventListener("close", () => {
  if (shown) location.reload();
});

document.getElementById("token-list")?.addEventListener("click", async ({ target }) => {
  if (!target.closest("[data-token-revoke]")) return;
  const { token, name } = target.closest("[data-token]").dataset;
  const yes = await ask({ title: `Revoke ${name}?`, text: "What uses it stops working at once.", action: "Revoke", danger: true });
  if (yes) api(`/account/tokens/${token}/revoke`).then(() => reloadWith("Token revoked")).catch(toastError);
});
