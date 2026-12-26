/* The photos of a page, one at a time over all of the window: any link with
 * data-photo opens it, as does an image written in HTML in a text, and the
 * others on the page come before and after. */
import { closeDialog } from "../ui/js/dialogs.js";
import { Zoom } from "./zoom.js";

const box = document.getElementById("lightbox");
const PHOTO = "[data-photo], .prose img";
const PAGES = "#pane, #preview, .panel-preview";
let photos = [];
let at = 0;
let zoom = null;

const addressOf = (photo) => photo.href || photo.src;
const imageOf = (photo) => (photo.matches("img") ? photo : photo.querySelector("img"));

// The photo a click was on. An image in a link of its own goes where that goes.
function photoAt(target) {
  const photo = target.closest(PHOTO);
  const link = photo?.closest("a");
  return photo?.closest(PAGES) && (!link || link.matches("[data-photo]")) ? link || photo : null;
}

const part = (name) => box.querySelector(`[data-lightbox="${name}"]`);

function show(to) {
  at = (to + photos.length) % photos.length;
  const photo = photos[at];
  const img = part("photo");
  zoom.whole(false);
  img.src = addressOf(photo);
  img.alt = imageOf(photo).alt || "Photo";
  part("whole").href = addressOf(photo);
  part("count").textContent = photos.length > 1 ? `${at + 1} of ${photos.length}` : "";
  // The next ones are there by the time they are asked for.
  for (const near of [1, -1]) new Image().src = addressOf(photos[(at + near + photos.length) % photos.length]);
}

function open(photo) {
  const all = [...photo.closest(PAGES).querySelectorAll(PHOTO)].map(photoAt);
  photos = [...new Set(all.filter(Boolean))];
  for (const name of ["back", "next"]) part(name).hidden = photos.length < 2;
  box.showModal();
  part("frame").focus();
  show(photos.indexOf(photo));
}

function onKey(event) {
  const act = {
    ArrowLeft: () => show(at - 1),
    ArrowRight: () => show(at + 1),
    "+": () => zoom.step(1),
    "=": () => zoom.step(1),
    "-": () => zoom.step(-1),
    0: () => zoom.whole(),
  }[event.key];
  if (!act || event.ctrlKey || event.metaKey || event.altKey) return;
  event.preventDefault();
  act();
}

if (box) {
  zoom = new Zoom(part("frame"), part("photo"), {
    changed: (scale, most) => {
      part("out").disabled = scale <= 1;
      part("in").disabled = scale >= most;
    },
    swiped: (way) => show(at + way),
    away: () => closeDialog(box),
  });
  part("in").addEventListener("click", () => zoom.step(1));
  part("out").addEventListener("click", () => zoom.step(-1));
  part("back").addEventListener("click", () => show(at - 1));
  part("next").addEventListener("click", () => show(at + 1));
  box.addEventListener("keydown", onKey);
  box.addEventListener("close", () => { part("photo").removeAttribute("src"); });
  document.addEventListener("click", (event) => {
    const photo = photoAt(event.target);
    if (!photo || event.ctrlKey || event.metaKey || event.shiftKey) return; // a tab of its own, as any link
    event.preventDefault();
    open(photo);
  });
}
