/* Settings > Tiles once it is connected, and the page of what waits for
 * someone: the changes on one side that aren't on the other yet. */
import { api, get, setBusy } from "../ui/js/api.js";
import { ask } from "../ui/js/ask.js";
import { formError } from "../ui/js/dom.js";
import { reloadWith, toast, toastError } from "../ui/js/toast.js";
import { byId, el } from "./csv-draw.js";

// ———— Settings ————

document.querySelectorAll("[data-tiles-way]").forEach((select) => {
  select.addEventListener("change", () => {
    api("/admin/tiles/ways", { [select.dataset.tilesWay]: select.value }).then(() => toast("Saved")).catch(toastError);
  });
});

byId("tiles-sync")?.addEventListener("click", ({ currentTarget: button }) => {
  setBusy(button, true);
  api("/admin/tiles/sync").then(() => reloadWith("Synced")).catch((err) => { setBusy(button, false); toastError(err); });
});

byId("tiles-end")?.addEventListener("click", async () => {
  const yes = await ask({ title: "Disconnect Tiles?", text: "Both keep what they have. The matches come back if you connect it again.", action: "Disconnect" });
  if (yes) api("/admin/tiles/disconnect").then(() => reloadWith("Disconnected")).catch(toastError);
});

byId("tiles-links")?.addEventListener("click", ({ target }) => {
  const row = target.closest("[data-tiles-unlink]")?.closest("[data-link]");
  if (row) api(`/admin/tiles/links/${row.dataset.link}/unlink`).then(() => { row.remove(); toast("Unlinked"); }).catch(toastError);
});

// ———— What waits ————

/* The page is drawn again after each decision, as one can settle others: a
 * new IP address in Tiles moves its page too. */
async function decide(row, body) {
  const buttons = row.querySelectorAll("button, select, input");
  buttons.forEach((part) => { part.disabled = true; });
  try {
    await api(`/tiles/${row.dataset.item}`, body);
    location.reload();
  } catch (err) {
    buttons.forEach((part) => { part.disabled = false; });
    toastError(err);
  }
}

async function remove(row) {
  const yes = await ask({ title: `Remove ${row.dataset.name} from Tiles?`, text: "Its tile and everything set up for it go.", action: "Remove", danger: true });
  if (yes) decide(row, { do: "remove" });
}

function edit(row) {
  const form = row.querySelector("form");
  form.hidden = !form.hidden;
  if (!form.hidden) form.elements.value.select();
}

document.addEventListener("click", ({ target }) => {
  const button = target.closest("[data-item] button"), row = button?.closest("[data-item]");
  if (!row) return;
  if ("edit" in button.dataset) edit(row);
  else if (button.dataset.do === "remove") remove(row);
  else if (button.dataset.do === "chosen") {
    const [what, value] = row.querySelector("select").value.split(":");
    decide(row, what === "match" ? { do: what, asset_id: Number(value) } : { do: what, kind: value });
  } else if (button.dataset.do) decide(row, { do: button.dataset.do });
});

document.addEventListener("submit", (event) => {
  const row = event.target.closest("[data-item]");
  if (!row) return;
  event.preventDefault();
  const { value } = event.target.elements.value;
  if (value.trim()) decide(row, { do: "value", value });
  else formError(event.target.querySelector(".form-error"), "Type what it should be.");
});

byId("tiles-apply")?.addEventListener("click", ({ currentTarget: button }) => {
  setBusy(button, true);
  api("/tiles/apply").then(({ count, problem }) => {
    reloadWith(problem || `${count.toLocaleString()} applied`);
  }).catch((err) => { setBusy(button, false); toastError(err); });
});

// What a service new in Tiles can be is worked out when the page is open.
async function offer(rows) {
  const { offers, assets, kinds } = await get("/tiles/new");
  for (const row of rows) {
    const found = offers[row.dataset.service], select = row.querySelector("select");
    if (!found) continue;
    row.querySelector(".tiles-about").textContent = found.about;
    select.replaceChildren(
      ...kinds.map(({ label, options }) => el("optgroup", { label }, ...options.map((kind) => new Option(`Add as ${kind.label}`, `add:${kind.value}`)))),
      el("optgroup", { label: "Here already" }, ...assets.map((asset) => new Option(`Same as ${asset.label}`, `match:${asset.value}`))),
    );
    select.value = found.match ? `match:${found.match}` : `add:${found.kind}`;
    select.disabled = false;
  }
}

const fresh = document.querySelectorAll("[data-item][data-service]");
if (fresh.length) offer(fresh).catch(toastError);
