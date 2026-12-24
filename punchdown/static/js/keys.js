/* One-key shortcuts, when nothing is being typed: n writes a document, a adds
 * hardware or software, e edits the record on screen, p pins it. Search's own
 * are in search.js. */
import { openDialogElement, plainKey } from "../ui/js/dom.js";

const KEYS = {
  n: '.dock [data-panel^="/docs/form"]',
  a: '.dock [data-panel^="/assets/new"]',
  e: '.topbar-actions .btn--primary[data-panel$="/form"]',
  p: ".topbar-actions [data-pin]",
};

document.addEventListener("keydown", (event) => {
  const selector = KEYS[event.key];
  if (!selector || !plainKey(event) || openDialogElement() || document.querySelector(":popover-open")) return;
  const button = document.querySelector(selector);
  if (!button) return;
  event.preventDefault();
  button.click();
});
