/* Writing a document: the page beside the form shows it as it will look, from
 * the server's own renderer, following what is typed and where. Where the two
 * don't fit side by side they take turns (panel.css). */
import { api } from "../ui/js/api.js";
import { setUpChoices } from "./choices.js";
import { followLinks } from "./connected.js";
import { smallOf } from "./files.js";
import { photosIn, setUpGallery } from "./gallery-field.js";
import { setUpEditor } from "./editor.js";
import { onForm } from "./panel.js";
import { setUpPhoto } from "./picture-fields.js";

const WAIT = 220;
const pane = document.getElementById("pane");
const preview = document.getElementById("preview");

function article() {
  const note = document.createElement("p");
  note.className = "preview-note";
  note.textContent = "Preview, not saved yet";
  const title = document.createElement("h1");
  title.className = "page-title page-head";
  const prose = document.createElement("div");
  prose.className = "prose";
  const cover = Object.assign(document.createElement("div"), { className: "doc-cover" });
  cover.append(document.createElement("img"));
  const gallery = document.createElement("div");
  gallery.className = "gallery-grid gallery-grid--preview";
  return { note, cover, title, prose, gallery };
}

// The featured image and the photos, as the form has them.
function drawPictures(form, cover, gallery) {
  const url = form.elements.cover.value;
  cover.hidden = !url;
  const img = cover.firstElementChild;
  if (url && img.getAttribute("src") !== url) img.src = url;
  const urls = photosIn(form).map(smallOf);
  if (gallery.dataset.urls === urls.join()) return;
  gallery.dataset.urls = urls.join();
  gallery.replaceChildren(...urls.map((src) => Object.assign(document.createElement("img"), { src, alt: "" })));
}

// The preview keeps level with the text: as far down as the text is.
function follow(text, box) {
  const room = text.scrollHeight - text.clientHeight;
  const share = room > 0 ? text.scrollTop / room : 0;
  if (box.closest(".panel")) box.scrollTop = share * (box.scrollHeight - box.clientHeight);
  else window.scrollTo(0, share * (document.documentElement.scrollHeight - window.innerHeight));
}

function setUpStarters(form, flow) {
  const starters = form.querySelector("#starters");
  if (!starters) return;
  const sync = () => { starters.hidden = Boolean(flow.store.value.trim()); };
  starters.addEventListener("click", (event) => {
    const button = event.target.closest("[data-starter]");
    if (button) flow.write(button.dataset.starter);
  });
  form.addEventListener("input", sync);
  sync();
}

// The pane as it was before anything was written.
function putBack() {
  document.documentElement.classList.remove("shows-preview");
  preview.hidden = true;
  preview.replaceChildren();
  pane.hidden = false;
}

// Where the preview has no room beside the text, a button turns between them.
function setUpToggle(toggle) {
  toggle.addEventListener("click", () => {
    const on = document.documentElement.classList.toggle("shows-preview");
    toggle.setAttribute("aria-pressed", String(on));
  });
}

// Draws the form's text as it will look, and connects what it links to.
function renderer(form, title, prose) {
  const connect = followLinks(form.querySelector('[data-chips="assets"]'));
  let turn = 0;
  let gone = false;
  let opened = null;
  const draw = async (mine) => {
    title.textContent = form.elements.title.value || "Untitled";
    try {
      if (mine > 1) await opened; // which says what was linked before
      const { html, linked } = await api(form.dataset.preview, { body: form.elements.body.value });
      if (gone || (mine !== turn && mine > 1)) return;
      if (mine === turn) prose.innerHTML = html; // the server's own, sanitized (markdown.py)
      connect(linked);
    } catch { /* offline for a moment: the last preview stays */ }
  };
  const render = () => {
    const drawn = draw(++turn);
    opened ??= drawn;
    return drawn;
  };
  return { render, stop: () => { gone = true; } };
}

onForm("document", (form) => {
  const flow = setUpEditor(form.elements.body);
  setUpChoices(form);
  setUpStarters(form, flow);
  setUpPhoto(form, form.querySelector("[data-photo-field]"));
  setUpGallery(form.querySelector("[data-gallery]"));
  setUpToggle(form.querySelector("#preview-toggle"));
  const { note, cover, title, prose, gallery } = article();
  const narrow = window.matchMedia("(max-width: 1180px)");
  const inPanel = document.createElement("div");
  inPanel.className = "panel-preview";
  form.querySelector(".panel-body").after(inPanel);
  let timer = null;
  const { render, stop } = renderer(form, title, prose);

  // In a window there is no page beside it.
  const alone = () => narrow.matches || Boolean(form.closest("dialog"));
  const place = () => {
    const home = alone() ? inPanel : preview;
    home.replaceChildren(note, cover, title, prose, gallery);
    preview.hidden = alone();
    pane.hidden = !alone();
    if (!alone()) document.documentElement.classList.remove("shows-preview");
  };
  const soon = () => { clearTimeout(timer); timer = setTimeout(render, WAIT); };
  const pictures = () => drawPictures(form, cover, gallery);
  form.addEventListener("input", () => { soon(); pictures(); });
  flow.el.addEventListener("scroll", () => follow(flow.el, alone() ? inPanel : preview), { passive: true });
  narrow.addEventListener("change", place);
  place();
  pictures();
  render();
  // Saved right after a link was written, it is connected all the same.
  form.ready = () => { clearTimeout(timer); return render(); };
  // Search takes the pane back while it is used (search.js).
  const showPane = () => { if (!alone()) { pane.hidden = false; preview.hidden = true; } };
  const search = document.getElementById("search-input");
  search.addEventListener("input", showPane);
  flow.el.addEventListener("focusin", place);

  return () => {
    stop();
    clearTimeout(timer);
    narrow.removeEventListener("change", place);
    search.removeEventListener("input", showPane);
    putBack();
  };
});
