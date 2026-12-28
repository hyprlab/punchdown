/* Settings > Import, from Hyprvolt: the file is checked first, which is the whole
 * import made and undone, and then sent again to be kept. */
import { reloadWith } from "../ui/js/toast.js";
import { byId, el, factRow, plural } from "./csv-draw.js";
import { sendFile } from "./files.js";
import { Stepper } from "./steps.js";

const opener = byId("hyprvolt-open");
const form = byId("hyprvolt-form");
let wizard = null, report = null;

function next(step) {
  if (step === "check") return { label: "Import", busy: "Importing…", ready: report?.total > 0 };
  return { label: "Next" };
}

function ask(more = {}) {
  const { file, key, restricted } = form.elements;
  return sendFile(form.getAttribute("action"), file.files[0], { key: key.value, restricted: restricted.checked ? "1" : "", ...more });
}

function draw() {
  const { total, already, made, left } = report;
  const here = already ? ` ${plural(already, "record")} ${already === 1 ? "is" : "are"} here already.` : "";
  byId("hyprvolt-sum").textContent = `${total ? "Nothing is saved yet." : "Nothing new in this file."}${here}`;
  wizard.slide.querySelectorAll("[data-made]").forEach((list) => list.replaceChildren(...made.map(factRow)));
  const out = byId("hyprvolt-left");
  out.hidden = !left.length;
  out.querySelector("ul").replaceChildren(...left.map((text) => el("li", { textContent: text })));
}

const FORWARD = {
  file: () => wizard.busily(async () => {
    report = await ask();
    draw();
    return "check";
  }),
  check: () => wizard.busily(async () => {
    report = await ask({ save: "1" });
    wizard.stale = true;
    draw();
    form.reset(); // the key is not kept
    Object.assign(wizard.part("see"), { href: "/hardware", hidden: false });
    if (!wizard.window.open) reloadWith("Imported");
    return "done";
  }),
};

if (opener) {
  wizard = new Stepper({
    prefix: "hyprvolt", opener, again: true, next, forward: FORWARD, back: { check: () => "file" },
    steps: ["file", "check", "done"],
    begin: () => wizard.open(wizard.at === "done" ? "file" : wizard.at),
  });
  // Enter in the key.
  form.addEventListener("submit", (event) => { event.preventDefault(); wizard.button.click(); });
}
