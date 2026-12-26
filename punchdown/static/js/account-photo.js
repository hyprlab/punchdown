/* Settings > Account: one's own photo, saved as it is chosen, and shown
 * wherever the account is without a reload. */
import { api } from "../ui/js/api.js";
import { toast, toastError } from "../ui/js/toast.js";
import { setUpPhoto, showPictures } from "./picture-fields.js";

const profile = document.getElementById("profile");

function show(url) {
  for (const place of document.querySelectorAll("[data-own-face]")) {
    place.classList.toggle("has-face", Boolean(url));
    place.style.setProperty("--face", url ? `url("${url}")` : "");
  }
}

function setUp(input) {
  let saved = input.value;
  const put = (url) => { input.value = url; showPictures(profile); };
  const save = async () => {
    const [url, before] = [input.value, saved];
    try {
      await api("/settings", { photo: url });
    } catch (err) { put(before); toastError(err); return; }
    saved = url;
    show(url);
    if (before) toast(url ? "Photo saved" : "Photo removed", "Undo", () => { put(before); save(); });
    else toast("Photo saved");
  };
  setUpPhoto(profile, profile.querySelector("[data-photo-field]"));
  input.addEventListener("input", save);
}

if (profile) setUp(profile.querySelector('[name="photo"]'));
