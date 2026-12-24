/* The icon chooser, as in Tiles: one search over every library, and a
 * person's own uploads. */
import { api } from "../ui/js/api.js";
import { ask } from "../ui/js/ask.js";
import { closeDialog } from "../ui/js/dialogs.js";
import { toastError } from "../ui/js/toast.js";
import { sendFile } from "./files.js";
import { make, paint, toneOf } from "./icon-draw.js";
import { search, SOURCES, uploads } from "./icon-sources.js";
import { iconOf } from "./suggest.js";

const IDEAS = ["server", "router", "camera", "database", "film", "cloud"];
const dialog = document.getElementById("icon-chooser");
const find = (selector) => dialog.querySelector(selector);
let place = "all";
let choose = null;
let turn = 0; // only the latest search may draw
let timer = null;
let summary = null; // what is said of the results there are

// onChoose is given the address icon() and iconOf() draw it from.
export function openChooser(onChoose) {
  choose = onChoose;
  dialog.showModal();
  go(place);
  uploads().then((files) => { find("#icon-uploads").textContent = files.length || ""; }).catch(() => {});
  find("#icon-search").select();
}

// Keep one found in a search, and say what to draw for it.
export async function useIcon({ source, icon }, img, color = "") {
  if (icon) return icon; // an upload is here already
  return (await api("/artwork/use", { source: source + color, tone: img ? toneOf(img) : "" })).icon;
}

const color = () => (find("#icon-tint").checked && !SOURCES[place].plain ? find("#icon-color").value : "");

function go(to) {
  place = to;
  dialog.querySelectorAll('[role="tab"]').forEach((tab) => {
    const on = tab.dataset.place === to;
    tab.classList.toggle("is-active", on);
    tab.setAttribute("aria-selected", String(on));
    tab.tabIndex = on ? 0 : -1;
  });
  find("#icon-search").placeholder = SOURCES[to].find;
  find("#icon-tint").disabled = Boolean(SOURCES[to].plain);
  find("#icon-color").disabled = !color();
  find("#icon-tint-note").textContent = SOURCES[to].plain || "";
  run();
}

async function run() {
  clearTimeout(timer);
  const mine = ++turn;
  const query = find("#icon-search").value.trim();
  if (!query && !SOURCES[place].browse) {
    blank(SOURCES[place].title, SOURCES[place].text, IDEAS.map((word) => [word, () => { find("#icon-search").value = word; run(); }]));
    return;
  }
  say("Searching");
  try {
    // "Everywhere" answers twice: uploads and logos at once, then the rest.
    for await (const found of search(place, query)) {
      if (mine !== turn) return;
      draw(found, query);
    }
  } catch (problem) {
    if (mine === turn) blank("The search didn't finish", problem.message, [["Try again", run]]);
  }
}

const say = (text) => { find("#icon-status").textContent = text; };

function draw({ icons, done, note }, query) {
  if (!icons.length) {
    if (done) nothing(query);
    return;
  }
  find("#icon-blank").hidden = true;
  find("#icon-results").hidden = false;
  find("#icon-results").classList.toggle("is-mixed", place === "all");
  // What is on screen stays put as more arrives under it.
  const old = new Map([...find("#icon-results").children].map((el) => [el.dataset.key, el]));
  find("#icon-results").replaceChildren(...icons.map((item) => old.get(item.source || item.icon) || result(item)));
  summary = () => {
    const count = find("#icon-results").childElementCount;
    return done ? note || `${count} ${count === 1 ? "icon" : "icons"}` : "Searching";
  };
  say(summary());
}

function result(item) {
  const plate = make("span", { class: "plate" });
  const button = make("button", { type: "button", class: "iconpick-button", title: item.source || item.label },
    plate, make("span", { class: "iconpick-name", text: item.label }), make("small", { text: item.from }));
  const el = make("div", { class: "iconpick", "data-key": item.source || item.icon }, button);
  button.addEventListener("click", () => pick(item, plate));
  if (item.upload) el.append(removal(item, el));
  // One a library lists and doesn't have isn't offered.
  paint(plate, item, color()).then((drawn) => {
    if (drawn || item.upload || !el.isConnected) return;
    el.remove();
    say(summary());
  });
  return el;
}

function pick(item, plate) {
  useIcon(item, plate.querySelector("img"), item.url ? "" : color()).then((icon) => {
    closeDialog(dialog);
    choose(icon);
  }).catch(toastError);
}

function removal(item, el) {
  const button = make("button", { type: "button", class: "iconbtn iconbtn--sm iconpick-delete", "aria-label": `Delete ${item.label}`, title: "Delete this upload" }, iconOf("close"));
  button.addEventListener("click", async () => {
    const text = "Anything that uses it goes back to the icon of its kind.";
    if (!(await ask({ title: `Delete ${item.label}?`, text, action: "Delete", danger: true }))) return;
    api(`/artwork/${item.upload}/delete`).then(() => { el.remove(); run(); }).catch(toastError);
  });
  return button;
}

function blank(title, text, actions = []) {
  say("");
  const buttons = actions.map(([label, act]) => {
    const button = make("button", { type: "button", class: "btn btn--xs", text: label });
    button.addEventListener("click", act);
    return button;
  });
  find("#icon-blank").replaceChildren(make("h3", { text: title }), make("p", { text }), make("div", {}, ...buttons));
  find("#icon-results").replaceChildren();
  find("#icon-results").hidden = true;
  find("#icon-blank").hidden = false;
}

function nothing(query) {
  if (place === "uploads" && !query) blank("Nothing uploaded yet", "Drop an SVG, PNG, JPEG or WebP anywhere in this window.");
  else if (place === "all") blank(`Nothing matches “${query}”`, "Try a shorter or more general word.");
  else blank(`Nothing matches “${query}” here`, "Another library may have it.", [["Look everywhere", () => go("all")]]);
}

// One upload is meant for what is being edited, so it is chosen at once.
async function upload(files) {
  const sent = [];
  for (const file of files) sent.push((await sendFile("/artwork/upload", file)).icon);
  if (sent.length === 1) {
    closeDialog(dialog);
    choose(sent[0]);
  } else {
    find("#icon-search").value = "";
    go("uploads");
  }
}

function setUpDrop() {
  const zone = find("#icon-drop");
  const files = (event) => event.dataTransfer?.types.includes("Files");
  dialog.addEventListener("dragover", (event) => { if (files(event)) { event.preventDefault(); zone.hidden = false; } });
  dialog.addEventListener("dragleave", (event) => { if (!dialog.contains(event.relatedTarget)) zone.hidden = true; });
  dialog.addEventListener("drop", (event) => {
    if (!files(event)) return;
    event.preventDefault();
    zone.hidden = true;
    upload([...event.dataTransfer.files]).catch(toastError);
  });
}

function onRailKey(event) {
  const tabs = [...dialog.querySelectorAll('[role="tab"]')];
  const at = tabs.indexOf(event.target);
  const to = { ArrowDown: at + 1, ArrowRight: at + 1, ArrowUp: at - 1, ArrowLeft: at - 1 }[event.key];
  if (at < 0 || to === undefined) return;
  event.preventDefault();
  const tab = tabs.at(to % tabs.length);
  go(tab.dataset.place);
  tab.focus();
}

if (dialog) {
  const input = find("#icon-search");
  input.addEventListener("input", () => { clearTimeout(timer); timer = setTimeout(run, 200); });
  input.addEventListener("keydown", (event) => { if (event.key === "Enter") { event.preventDefault(); run(); } });
  find("#icon-rail").addEventListener("click", (event) => { const tab = event.target.closest("[data-place]"); if (tab) go(tab.dataset.place); });
  find("#icon-rail").addEventListener("keydown", onRailKey);
  const recolor = () => {
    find("#icon-color").disabled = !color();
    dialog.querySelectorAll(".glyph").forEach((svg) => { svg.style.color = color(); });
  };
  find("#icon-tint").addEventListener("change", recolor);
  find("#icon-color").addEventListener("input", recolor);
  find("#icon-upload").addEventListener("click", () => find("#icon-file").click());
  find("#icon-file").addEventListener("change", (event) => { upload([...event.target.files]).catch(toastError); event.target.value = ""; });
  dialog.addEventListener("close", () => { turn++; });
  setUpDrop();
}
