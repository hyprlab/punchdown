/* The icon and the photo of a piece of hardware or software, or a document's
 * featured image, in its form. Each field's hidden input holds an address the
 * server gave (artwork.py, files.py), so a draft has them too. */
import { setBusy } from "../ui/js/api.js";
import { toastError } from "../ui/js/toast.js";
import { sendFile, smallOf } from "./files.js";
import { showGallery } from "./gallery-field.js";
import { openChooser, useIcon } from "./icon-chooser.js";
import { make, paint } from "./icon-draw.js";
import { logosFor } from "./icon-sources.js";
import { iconOf } from "./suggest.js";

// What the logos to suggest are looked for by, the best first.
const NAMES = ["name", "details.platform", "details.engine", "details.tool", "details.os", "details.maker"];
const WAIT = 350;

export function showPictures(form) {
  form.querySelectorAll("[data-icon-field]").forEach(showIcon);
  form.querySelectorAll("[data-photo-field]").forEach(showPhoto);
  form.querySelectorAll("[data-gallery]").forEach(showGallery);
}

function showIcon(icon) {
  const chosen = icon.querySelector("input").value;
  icon.querySelector(".plate").replaceChildren(iconOf(chosen || icon.dataset.iconField));
  icon.querySelector("[data-clear]").hidden = !chosen;
}

function showPhoto(photo) {
  const url = photo.querySelector("input").value;
  const spot = photo.querySelector(".photo-spot");
  spot.replaceChildren(url ? make("img", { src: smallOf(url), alt: "The photo" }) : iconOf("image"));
  photo.querySelector("[data-clear]").hidden = !url;
}

function set(form, field, value) {
  const input = field.querySelector("input");
  input.value = value;
  showPictures(form);
  input.dispatchEvent(new Event("input", { bubbles: true }));
}

async function sendPhoto(form, field, file) {
  if (!file) return;
  const button = field.querySelector("[data-choose].btn"); // the featured image has only its spot
  const busy = (on) => {
    field.querySelector(".photo-spot").classList.toggle("is-sending", on);
    if (button) setBusy(button, on);
  };
  busy(true);
  try {
    set(form, field, (await sendFile("/files/photo", file)).url);
  } catch (problem) {
    toastError(problem);
  }
  busy(false);
}

export function setUpPhoto(form, field) {
  const file = field.querySelector("input[type=file]");
  field.addEventListener("click", (event) => {
    if (event.target.closest("[data-choose]")) file.click();
    if (event.target.closest("[data-clear]")) set(form, field, "");
  });
  file.addEventListener("change", () => { sendPhoto(form, field, file.files[0]); file.value = ""; });
  field.addEventListener("dragover", (event) => event.preventDefault());
  field.addEventListener("drop", (event) => { event.preventDefault(); sendPhoto(form, field, event.dataTransfer.files[0]); });
}

function suggestion(form, field, item) {
  const plate = make("span", { class: "plate" });
  const button = make("button", { type: "button", title: item.label, "aria-label": `Use the ${item.label} logo` }, plate);
  button.addEventListener("click", () => {
    useIcon(item, plate.querySelector("img")).then((icon) => set(form, field, icon)).catch(toastError);
  });
  paint(plate, item).then((drawn) => { if (!drawn) button.remove(); });
  return button;
}

function setUpSuggestions(form, field) {
  const list = form.querySelector("[data-logos]");
  let shown = "";
  let timer = null;
  const draw = async () => {
    const chosen = field.querySelector("input").value;
    const names = NAMES.map((name) => form.querySelector(`[name="${name}"]`)?.value.trim()).filter(Boolean);
    const found = chosen ? [] : await logosFor(names);
    const key = found.map((item) => item.source).join();
    list.hidden = !found.length;
    if (key === shown) return;
    shown = key;
    list.querySelector("div").replaceChildren(...found.map((item) => suggestion(form, field, item)));
  };
  form.addEventListener("input", () => { clearTimeout(timer); timer = setTimeout(draw, WAIT); });
  draw();
}

export function setUpPictures(form) {
  const icon = form.querySelector("[data-icon-field]");
  icon.addEventListener("click", (event) => {
    if (event.target.closest("[data-choose]")) openChooser((address) => set(form, icon, address));
    if (event.target.closest("[data-clear]")) set(form, icon, "");
  });
  setUpPhoto(form, form.querySelector("[data-photo-field]"));
  setUpSuggestions(form, icon);
}
