/* Settings > Import, from Hyprvolt: the file is checked first, which is the whole
 * import made and undone, and then sent again to be kept. */
import { setBusy } from "../ui/js/api.js";
import { formError } from "../ui/js/dom.js";
import { reloadWith, toastError } from "../ui/js/toast.js";
import { sendFile } from "./files.js";

const form = document.getElementById("import-form");
const modal = document.getElementById("settings-modal");
const found = document.getElementById("import-found");
let saved = false;
const part = (name) => found.querySelector(`[data-${name}]`);

function row({ what, count }) {
  const line = document.createElement("div");
  line.className = "fact";
  const term = document.createElement("dt");
  term.textContent = what;
  const value = document.createElement("dd");
  value.textContent = count;
  line.append(term, value);
  return line;
}

function show(report) {
  const already = report.already ? ` ${report.already} are here already.` : "";
  const verb = report.saved ? "Imported" : "This brings";
  part("title").textContent = report.total ? `${verb}:${already}` : `Nothing new in this file.${already}`;
  part("made").replaceChildren(...report.made.map(row));
  part("left").replaceChildren(...report.left.map((text) => {
    const item = document.createElement("li");
    item.textContent = text;
    return item;
  }));
  part("left-block").hidden = !report.left.length;
  part("import").hidden = report.saved || !report.total;
  part("done").hidden = !report.saved;
  found.hidden = false;
  found.scrollIntoView({ block: "nearest", behavior: "smooth" });
}

async function send(button, save) {
  const problem = form.querySelector("[data-error]");
  const { file, key, restricted } = form.elements;
  formError(problem);
  setBusy(button, true);
  try {
    const report = await sendFile(form.getAttribute("action"), file.files[0], { key: key.value, restricted: restricted.checked ? "1" : "", save: save ? "1" : "" });
    saved ||= report.saved;
    show(report);
    if (report.saved && !modal.open) reloadWith("Imported");
  } catch (err) {
    formError(problem, err.message);
    if (!modal.open) toastError(err);
    if (!save) found.hidden = true;
  }
  setBusy(button, false);
}

if (form) {
  form.addEventListener("submit", (event) => { event.preventDefault(); send(form.querySelector('[type="submit"]'), false); });
  // Another file or key: what was found is of the last one.
  form.addEventListener("input", () => { found.hidden = true; });
  part("import").addEventListener("click", () => send(part("import"), true));
  // The page behind was drawn before what is new.
  modal.addEventListener("close", () => { if (saved) location.reload(); });
}
