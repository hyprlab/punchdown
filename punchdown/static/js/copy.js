/* Copying: an address, a password, a block of code. The button turns into a
 * tick for a moment, which is the whole answer. */
import { api } from "../ui/js/api.js";
import { toastError } from "../ui/js/toast.js";
import { iconOf } from "./suggest.js";

// navigator.clipboard is there only over HTTPS and on localhost, and the app
// is mostly opened by its address on a LAN.
export async function copyText(text) {
  if (navigator.clipboard && window.isSecureContext) return navigator.clipboard.writeText(text);
  const area = document.createElement("textarea");
  area.value = text;
  area.setAttribute("readonly", "");
  Object.assign(area.style, { position: "fixed", opacity: "0" });
  document.body.append(area);
  area.select();
  const copied = document.execCommand("copy");
  area.remove();
  if (!copied) throw new Error("The browser didn't allow copying.");
  return undefined;
}

export function showCopied(button) {
  if (button.classList.contains("is-copied")) return;
  const icon = button.querySelector("svg:last-of-type");
  const tick = iconOf("tick");
  button.classList.add("is-copied");
  icon.replaceWith(tick);
  setTimeout(() => { tick.replaceWith(icon); button.classList.remove("is-copied"); }, 1300);
}

function copyFrom(button, text) {
  copyText(text).then(() => showCopied(button)).catch(toastError);
}

const password = (button) => api(button.closest("[data-login]").dataset.login).then((data) => data.password);

async function togglePassword(button) {
  const output = button.closest("[data-login]").querySelector("output");
  if (output.dataset.shown) {
    output.textContent = "••••••••";
    delete output.dataset.shown;
  } else {
    output.textContent = await password(button);
    output.dataset.shown = "1";
  }
  button.querySelector("svg").replaceWith(iconOf(output.dataset.shown ? "eye-off" : "eye"));
}

document.addEventListener("click", (event) => {
  const button = event.target.closest("button");
  if (!button) return;
  if (button.matches("[data-copy]")) copyFrom(button, button.dataset.copy);
  else if (button.matches("[data-copy-code]")) copyFrom(button, button.closest(".code").querySelector("code").textContent);
  else if (button.matches("[data-login-show]")) togglePassword(button).catch(toastError);
  else if (button.matches("[data-login-copy]")) password(button).then((text) => copyFrom(button, text)).catch(toastError);
});
