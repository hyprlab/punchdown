/* Search, in the content pane. Ctrl/Cmd+K, / when nothing else has the
 * keyboard, the topbar's pill or the dock's Search button turn the topbar
 * into a search field; the results take the list's place as the server
 * renders any list (?q=...&partial=1), so they page, pin and open like it.
 * The query is in the URL, so a reload or a link keeps it. */
import { openDialogElement, plainKey } from "../ui/js/dom.js";
import { watchPager } from "./paging.js";
import { closeRecord } from "./record-view.js";
import { openRecord, recordsRoot } from "./records.js";
import { setSidebar } from "../ui/js/sidebar.js";
import { toast } from "../ui/js/toast.js";

var content = document.querySelector(".content");
var form = document.getElementById("search-form");
var input = document.getElementById("search-input");
var timer = null;
var seq = 0;
var shown = form ? queryOf(input.value) : "";   // the query the pane shows

// "Ctrl " in a shortcut hint is the command key on Apple devices.
if (/Mac|iPhone|iPad/.test(navigator.platform)) {
  document.querySelectorAll("kbd[data-mod-kbd]").forEach(function (kbd) {
    kbd.textContent = kbd.textContent.replace("Ctrl ", "⌘");
  });
}

// Under two characters a search would match nearly everything: the list stays.
function queryOf(text) {
  text = text.trim();
  return text.length >= 2 ? text : "";
}

function searching() { return content.classList.contains("is-searching"); }

function listUrl(query, partial) {
  var params = new URLSearchParams(location.search);
  params.delete("open");
  params.delete("page");
  if (query) params.set("q", query); else params.delete("q");
  if (partial) {
    params.set("partial", "1");
    params.set("view", recordsRoot.getAttribute("data-view"));
  }
  var qs = params.toString();
  return location.pathname + (qs ? "?" + qs : "");
}

// Sequenced, so a slow answer to an old query never replaces a newer one.
function show(query) {
  if (query === shown) return Promise.resolve();
  shown = query;
  var mine = ++seq;
  return fetch(listUrl(query, true), { headers: { "Accept": "text/html" } })
    .then(function (resp) {
      if (!resp.ok) throw new Error();
      return resp.text();
    })
    .then(function (html) {
      if (mine !== seq) return;
      recordsRoot.innerHTML = html;
      history.replaceState(history.state, "", listUrl(query));
      watchPager();
    })
    .catch(function () {
      if (mine !== seq) return;
      shown = null;   // so the same query can be tried again
      toast("Couldn't search right now.", null, null, true);
    });
}

function openSearch() {
  if (!form || openDialogElement()) return;
  setSidebar(false);   // opened from the phone drawer, it shuts behind
  closeRecord();
  content.classList.add("is-searching");
  input.focus();
  input.select();
}

function closeSearch() {
  if (!searching()) return;
  clearTimeout(timer);
  content.classList.remove("is-searching");
  input.value = "";
  input.blur();
  show("");
  history.replaceState(history.state, "", listUrl(""));
}

function openFirst() {
  var first = recordsRoot.querySelector("[data-item]");
  if (first && shown) openRecord(parseInt(first.getAttribute("data-item"), 10));
}

function onKey(e) {
  if (e.key === "Escape") { e.preventDefault(); closeSearch(); }
  else if (e.key === "ArrowDown") {
    var first = recordsRoot.querySelector("[data-item]");
    if (first) { e.preventDefault(); first.focus(); }
  }
}

if (form) {
  input.addEventListener("input", function () {
    clearTimeout(timer);
    timer = setTimeout(function () { show(queryOf(input.value)); }, 150);
  });
  input.addEventListener("keydown", onKey);
  // Enter opens the first result, once the results are for what was typed.
  form.addEventListener("submit", function (e) {
    e.preventDefault();
    clearTimeout(timer);
    show(queryOf(input.value)).then(openFirst);
  });
  document.getElementById("search-close").addEventListener("click", closeSearch);
  // Escape from a result goes back to the list, unless a record has it.
  document.addEventListener("keydown", function (e) {
    if (e.key === "Escape" && !e.defaultPrevented && searching() && plainKey(e) && !openDialogElement()) {
      closeSearch();
    }
  });
}

// The topbar's search pill, the dock's Search button, and any other.
document.addEventListener("click", function (e) {
  if (e.target.closest("[data-open-search]")) openSearch();
});

// On every page: these keys are the app's even where there is nothing to search.
document.addEventListener("keydown", function (e) {
  if ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === "k") {
    e.preventDefault();
    openSearch();
    return;
  }
  if (plainKey(e) && !openDialogElement() && e.key === "/") { e.preventDefault(); openSearch(); }
});
