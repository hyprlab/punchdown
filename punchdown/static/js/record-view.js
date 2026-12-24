/* An open record, in the content pane: its article in the list's place, its
 * actions in the topbar, and their keys. Opened from a card or a search
 * result, or by ?open=<id>, which also makes it a link. Back, Escape and the
 * browser's back button return to the list, scrolled where it was. */
import { api, get } from "../ui/js/api.js";
import { openDialog } from "../ui/js/dialogs.js";
import { openDialogElement, plainKey } from "../ui/js/dom.js";
import { resetItemForm } from "./record-form.js";
import { itemIds, onOpenRecord, removeCard, setCardDone, setCardPinned } from "./records.js";
import { reloadWith, toast, toastError } from "../ui/js/toast.js";

var content = document.querySelector(".content");
var view = document.getElementById("record-view");
var currentItem = null;
var listScroll = 0;
var opening = 0;   // the latest open asked for; closing cancels any pending
var SCROLL_KEY = "app-record-scroll";

export function isReading() { return !!content && content.classList.contains("is-reading"); }

function setBackLabel() {
  var label = document.getElementById("record-back-label");
  var to = content.classList.contains("is-searching") ? "Search" : label.getAttribute("data-list");
  label.textContent = to;
  document.getElementById("record-back").setAttribute("aria-label", "Back to " + to);
}

function renderButtons(item) {
  var pin = document.getElementById("record-pin");
  pin.classList.toggle("is-pinned", item.pinned);
  pin.setAttribute("title", item.pinned ? "Unpin (p)" : "Pin (p)");
  var done = document.getElementById("record-done");
  done.classList.toggle("is-done", item.done);
  done.setAttribute("title", item.done ? "Mark as open (d)" : "Mark as done (d)");
}

function renderRecord(item) {
  currentItem = item;
  document.getElementById("record-title").textContent = item.title;
  document.getElementById("record-kicker").textContent = item.done ? "Done" : "Open";
  document.getElementById("record-meta").textContent = "Created " +
    new Date(item.created_at).toLocaleString(undefined, { dateStyle: "medium", timeStyle: "short" });
  // textContent, never innerHTML: the body is whatever the user typed.
  var body = document.getElementById("record-body");
  body.textContent = "";
  (item.body || "").split(/\n{2,}/).forEach(function (para) {
    if (!para.trim()) return;
    var p = document.createElement("p");
    p.textContent = para;
    body.appendChild(p);
  });
  renderButtons(item);
}

// A record opened from the list is a step in the history, so the browser's
// back button returns to the list; moving between records replaces it.
function setOpenParam(id, push) {
  var params = new URLSearchParams(location.search);
  if (id) params.set("open", id); else params.delete("open");
  var qs = params.toString();
  var url = location.pathname + (qs ? "?" + qs : "");
  if (push) history.pushState({ fromList: true }, "", url);
  else history.replaceState({ fromList: !!(history.state && history.state.fromList) }, "", url);
  // This entry's scroll is the article's, which arrives after the page does.
  history.scrollRestoration = id ? "manual" : "auto";
}

function show(item, scroll) {
  if (!isReading()) {
    listScroll = window.scrollY;
    content.classList.add("is-reading");
  }
  setBackLabel();
  renderRecord(item);
  window.scrollTo(0, scroll || 0);
}

function hide() {
  currentItem = null;
  opening++;
  if (!isReading()) return;
  content.classList.remove("is-reading");
  // Emptied, so the next record never shows this one while it loads.
  ["record-title", "record-kicker", "record-meta", "record-body"].forEach(function (id) {
    document.getElementById(id).textContent = "";
  });
  window.scrollTo(0, listScroll);
}

// opts: push (opened from the list), fromHistory (the URL is already right),
// scroll (where to put the article).
function openItem(id, opts) {
  opts = opts || {};
  var push = opts.push && !isReading();
  var mine = ++opening;
  get("/items/" + id).then(function (data) {
    if (mine !== opening) return;   // closed, or another opened, meanwhile
    if (!opts.fromHistory) setOpenParam(id, push);
    show(data.item, opts.scroll);
  }).catch(function (err) {
    toastError(err);
    if (opts.fromHistory) closeRecord();
  });
}

export function closeRecord() {
  if (!isReading()) return;
  // At once, not on the popstate that follows: what comes next (the list, a
  // search) must not wait for the history to catch up.
  hide();
  if (history.state && history.state.fromList) history.back();
  else setOpenParam(null);
}

function openSibling(step) {
  if (!currentItem) return;
  var ids = itemIds();
  var at = ids.indexOf(currentItem.id);
  if (at !== -1 && ids[at + step] !== undefined) openItem(ids[at + step]);
}

function toggle(field, setCard) {
  if (!currentItem) return;
  var change = {};
  change[field] = !currentItem[field];
  api("/items/" + currentItem.id, change).then(function (data) {
    if (currentItem && currentItem.id === data.item.id) renderRecord(data.item);
    setCard(data.item.id, data.item[field]);
  }).catch(toastError);
}
function togglePin() { toggle("pinned", setCardPinned); }
function toggleDone() { toggle("done", setCardDone); }

function editCurrent() {
  if (!currentItem) return;
  openDialog("item-modal");   // opens empty, then the record goes in
  resetItemForm(currentItem);
}

function copyText(text) {
  if (navigator.clipboard && window.isSecureContext) {
    return navigator.clipboard.writeText(text);
  }
  // Plain HTTP on a LAN has no clipboard API, so fall back to the old way.
  return new Promise(function (resolve) {
    var ta = document.createElement("textarea");
    ta.value = text;
    ta.setAttribute("readonly", "");
    ta.style.position = "fixed";
    ta.style.opacity = "0";
    (openDialogElement() || document.body).appendChild(ta);
    ta.select();
    try { document.execCommand("copy"); } catch (_) {}
    ta.remove();
    resolve();
  });
}

function copyLink() {
  if (!currentItem) return;
  var btn = this;
  copyText(location.origin + "/?open=" + currentItem.id).then(function () {
    btn.classList.add("show-tip");
    setTimeout(function () { btn.classList.remove("show-tip"); }, 1200);
  });
}

function deleteCurrent() {
  if (!currentItem) return;
  var id = currentItem.id;
  api("/items/" + id + "/delete").then(function (data) {
    removeCard(id);
    closeRecord();
    // Undo instead of a confirm dialog: the delete happens at once, and the
    // snapshot the server returned is enough to put it back.
    toast("Record deleted", "Undo", function () {
      api("/items/restore", data.item)
        .then(function () { reloadWith("Record restored"); })
        .catch(toastError);
    });
  }).catch(toastError);
}

var KEYS = {
  j: function () { openSibling(1); },
  k: function () { openSibling(-1); },
  p: togglePin,
  d: toggleDone,
  e: editCurrent,
  Escape: closeRecord
};

function bindButtons() {
  var clicks = {
    "record-back": closeRecord,
    "record-prev": function () { openSibling(-1); },
    "record-next": function () { openSibling(1); },
    "record-pin": togglePin,
    "record-done": toggleDone,
    "record-edit": editCurrent,
    "record-copy": copyLink,
    "record-delete": deleteCurrent
  };
  Object.keys(clicks).forEach(function (id) {
    document.getElementById(id).addEventListener("click", clicks[id]);
  });
}

function openFromUrl(scroll) {
  var id = parseInt(new URLSearchParams(location.search).get("open"), 10);
  if (id) openItem(id, { fromHistory: true, scroll: scroll });
  else hide();
}

// A reload comes back to the same place in the article. The history entry
// can't keep it: a state replaced as the page goes away is not saved.
function rememberScroll() {
  try {
    if (isReading()) {
      sessionStorage.setItem(SCROLL_KEY, JSON.stringify({ url: location.href, scroll: window.scrollY }));
    } else {
      sessionStorage.removeItem(SCROLL_KEY);
    }
  } catch (_) {}
}
function rememberedScroll() {
  var nav = (performance.getEntriesByType && performance.getEntriesByType("navigation")[0]) || {};
  var saved = null;
  try {
    saved = JSON.parse(sessionStorage.getItem(SCROLL_KEY) || "null");
    sessionStorage.removeItem(SCROLL_KEY);
  } catch (_) {}
  return nav.type === "reload" && saved && saved.url === location.href ? saved.scroll : 0;
}

if (view) {
  onOpenRecord(function (id) { openItem(id, { push: true }); });
  bindButtons();

  document.addEventListener("keydown", function (e) {
    if (!isReading() || !plainKey(e) || openDialogElement() || !KEYS[e.key]) return;
    e.preventDefault();   // and so search.js leaves this Escape alone
    KEYS[e.key]();
  });

  window.addEventListener("popstate", function () { openFromUrl(0); });
  window.addEventListener("pagehide", rememberScroll);
  if (isReading()) {
    history.scrollRestoration = "manual";
    openFromUrl(rememberedScroll());
  }
}
