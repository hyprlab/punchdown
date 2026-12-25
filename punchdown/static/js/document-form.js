/* Writing a document: the page beside the form shows it as it will look, from
 * the server's own renderer, following what is typed and where. Where the two
 * don't fit side by side they take turns (panel.css). */
import { api } from "../ui/js/api.js";
import { setUpChoices } from "./choices.js";
import { followLinks } from "./connected.js";
import { setUpEditor } from "./editor.js";
import { onForm } from "./panel.js";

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
  return { note, title, prose };
}

// The preview keeps level with the text: as far down as the text is.
function follow(area, box) {
  const room = area.scrollHeight - area.clientHeight;
  const share = room > 0 ? area.scrollTop / room : 0;
  if (box.closest(".panel")) box.scrollTop = share * (box.scrollHeight - box.clientHeight);
  else window.scrollTo(0, share * (document.documentElement.scrollHeight - window.innerHeight));
}

function setUpStarters(form, area) {
  const starters = form.querySelector("#starters");
  if (!starters) return;
  const sync = () => { starters.hidden = Boolean(area.value.trim()); };
  starters.addEventListener("click", (event) => {
    const button = event.target.closest("[data-starter]");
    if (!button) return;
    area.value = button.dataset.starter;
    area.dispatchEvent(new Event("input", { bubbles: true }));
    area.focus();
    area.setSelectionRange(0, 0);
  });
  area.addEventListener("input", sync);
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
  const area = form.elements.body;
  setUpChoices(form);
  setUpEditor(area);
  setUpStarters(form, area);
  setUpToggle(form.querySelector("#preview-toggle"));
  const { note, title, prose } = article();
  const narrow = window.matchMedia("(max-width: 1180px)");
  const inPanel = document.createElement("div");
  inPanel.className = "panel-preview";
  form.querySelector(".panel-body").after(inPanel);
  let timer = null;
  const { render, stop } = renderer(form, title, prose);

  const place = () => {
    const home = narrow.matches ? inPanel : preview;
    home.replaceChildren(note, title, prose);
    preview.hidden = narrow.matches;
    pane.hidden = !narrow.matches;
    if (!narrow.matches) document.documentElement.classList.remove("shows-preview");
  };
  const soon = () => { clearTimeout(timer); timer = setTimeout(render, WAIT); };
  form.addEventListener("input", soon);
  area.addEventListener("scroll", () => follow(area, narrow.matches ? inPanel : preview), { passive: true });
  narrow.addEventListener("change", place);
  place();
  render();
  // Saved right after a link was written, it is connected all the same.
  form.ready = () => { clearTimeout(timer); return render(); };
  // Search takes the pane back while it is used (search.js).
  const showPane = () => { if (!narrow.matches) { pane.hidden = false; preview.hidden = true; } };
  const search = document.getElementById("search-input");
  search.addEventListener("input", showPane);
  area.addEventListener("focus", place);

  return () => {
    stop();
    clearTimeout(timer);
    narrow.removeEventListener("change", place);
    search.removeEventListener("input", showPane);
    putBack();
  };
});
