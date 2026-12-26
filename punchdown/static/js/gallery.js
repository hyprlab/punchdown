/* The photos under a document: one chosen is shown large above the others, in
 * the page itself, with the ones before and after a key or a click away. */
import { iconOf } from "./suggest.js";

const thumbsOf = (gallery) => [...gallery.querySelectorAll(".gallery-thumb")];

function button(name, label, icon, act) {
  const made = document.createElement("button");
  made.type = "button";
  made.className = `iconbtn gallery-${name}`;
  made.title = label;
  made.setAttribute("aria-label", label);
  made.append(iconOf(icon));
  made.addEventListener("click", act);
  return made;
}

function stageOf(gallery) {
  const there = gallery.querySelector(".gallery-stage");
  if (there) return there;
  const stage = document.createElement("div");
  stage.className = "gallery-stage";
  const whole = document.createElement("a");
  Object.assign(whole, { target: "_blank", title: "Open the whole photo" });
  whole.append(document.createElement("img"));
  const count = document.createElement("span");
  count.className = "gallery-count";
  stage.append(whole, count, button("close", "Close", "close", () => close(gallery)));
  if (thumbsOf(gallery).length > 1) {
    stage.append(button("back", "Photo before", "back", () => step(gallery, -1)), button("next", "Next photo", "chevron-right", () => step(gallery, 1)));
  }
  gallery.querySelector(".gallery-grid").before(stage);
  return stage;
}

function show(gallery, thumb) {
  const thumbs = thumbsOf(gallery);
  const stage = stageOf(gallery);
  const { href } = thumb;
  const { alt } = thumb.querySelector("img");
  stage.querySelector("a").href = href;
  Object.assign(stage.querySelector("img"), { src: href, alt });
  stage.querySelector(".gallery-count").textContent = `${thumbs.indexOf(thumb) + 1} of ${thumbs.length}`;
  for (const each of thumbs) each.toggleAttribute("aria-current", each === thumb);
}

function step(gallery, by) {
  const thumbs = thumbsOf(gallery);
  const at = thumbs.findIndex((thumb) => thumb.hasAttribute("aria-current"));
  show(gallery, thumbs[(at + by + thumbs.length) % thumbs.length]);
}

function close(gallery) {
  const thumb = gallery.querySelector("[aria-current]");
  gallery.querySelector(".gallery-stage").remove();
  thumb.removeAttribute("aria-current");
  thumb.focus();
}

document.addEventListener("click", (event) => {
  const thumb = event.target.closest(".gallery-thumb");
  if (!thumb || event.ctrlKey || event.metaKey || event.shiftKey) return;
  event.preventDefault();
  const gallery = thumb.closest(".gallery");
  if (thumb.hasAttribute("aria-current")) { close(gallery); return; }
  show(gallery, thumb);
  gallery.querySelector(".gallery-stage").scrollIntoView({ block: "nearest" });
});

document.addEventListener("keydown", (event) => {
  const gallery = event.target.closest?.(".gallery:has(.gallery-stage)");
  const by = { ArrowLeft: -1, ArrowRight: 1 }[event.key];
  if (!gallery || !by) return;
  event.preventDefault();
  step(gallery, by);
});
