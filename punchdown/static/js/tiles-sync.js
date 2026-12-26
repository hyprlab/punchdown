/* The connection of the record on screen with its service in Tiles: how the
 * two differ, bringing one to the other, and taking them apart. */
import { api, get, setBusy } from "../ui/js/api.js";
import { reloadWith, toast, toastError } from "../ui/js/toast.js";
import { byId, el, plural } from "./csv-draw.js";

const pop = byId("sync-pop"), opener = byId("sync-open");
const part = pop?.querySelector("[data-sync]");
const SAID = { sync: () => "Synced", way: () => "Saved", pull: (count) => `${plural(count, "field")} pulled from Tiles`, push: (count) => `${plural(count, "field")} pushed to Tiles` };

const buttonFor = (what) => part.querySelector(`.sync-all [data-do="${what}"]`);

function side(name, value, what, field, may) {
  const use = el("button", { type: "button", className: "btn btn--xs", textContent: "Use this", ariaLabel: `Use what ${name} has`, disabled: !may });
  Object.assign(use.dataset, { do: what, field });
  return el("div", { className: "sync-side" }, el("small", { textContent: name }), el("span", { className: `tiles-value${value ? "" : " is-none"}`, textContent: value || "Nothing" }), use);
}

function draw({ gone, waiting, differs }) {
  part.querySelector(".sync-said").textContent = gone ? "It isn't in Tiles any more." : differs.length ? `${plural(differs.length, "field differs", "fields differ")}` : "Both are the same.";
  part.querySelector(".sync-differs").replaceChildren(...differs.map(({ field, label, theirs, ours, may_push: may }) => el("li", {}, el("strong", { textContent: label }),
    side("Tiles", theirs, "pull", field, true), side("Punchdown", ours, "push", field, may))));
  buttonFor("pull").disabled = !differs.some(({ theirs }) => theirs);
  buttonFor("push").disabled = !differs.some(({ ours, may_push: may }) => ours && may);
  opener.classList.toggle("has-dot", waiting > 0);
}

async function load() {
  try {
    draw(await get(part.dataset.sync));
  } catch (err) {
    part.querySelector(".sync-said").textContent = err.message;
  }
}

// The page is drawn again when the record on it was changed.
async function act(body) {
  const { changed, count, problem } = await api(part.dataset.sync, body);
  const said = problem || SAID[body.do](count);
  if (changed) { reloadWith(said); return; }
  toast(said);
}

async function disconnect() {
  const { link } = await api(part.dataset.sync, { do: "part" });
  pop.hidePopover();
  opener.hidden = true;
  toast(`${part.dataset.name} is disconnected from Tiles`, "Undo", () => {
    api(`${part.dataset.sync}/join`, { link }).then(() => { opener.hidden = false; toast("Connected again"); }).catch(toastError);
  });
}

if (pop) {
  pop.addEventListener("toggle", (event) => { if (event.newState === "open") load(); });
  part.addEventListener("click", async ({ target }) => {
    const button = target.closest("[data-do]");
    if (!button) return;
    const { do: what, field } = button.dataset, busy = button.querySelector(".btn-busy");
    if (busy) setBusy(button, true); else button.disabled = true;
    try {
      await (what === "part" ? disconnect() : act({ do: what, field }));
    } catch (err) {
      toastError(err);
    }
    if (busy) setBusy(button, false); else button.disabled = false;
    if (what !== "part") load();
  });
  part.querySelector("[data-sync-way]").addEventListener("change", ({ target }) => {
    part.querySelector('[data-do="sync"]').disabled = target.value === "hand";
    act({ do: "way", way: target.value }).then(load).catch(toastError);
  });
}
