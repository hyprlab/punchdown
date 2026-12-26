/* Settings > Tiles once it is connected, and the page of what waits for
 * someone: the changes on one side that aren't on the other yet. */
import { api, get, setBusy } from "../ui/js/api.js";
import { ask } from "../ui/js/ask.js";
import { formError } from "../ui/js/dom.js";
import { reloadWith, toast, toastError } from "../ui/js/toast.js";
import { byId } from "./csv-draw.js";
import { assetGroups, Picker, sayPicked } from "./picker.js";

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
  const buttons = row.querySelectorAll("button, input");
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
    decide(row, chosen.get(row));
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
const OFFERS = "tiles-offers", chosen = new Map();
const sayWhat = (row, body, text) => { chosen.set(row, body); sayPicked(row.querySelector(`[popovertarget="${OFFERS}"]`), text); };
const add = ({ value, label, icon }) => ({ value: `add-${value}`, label: `Add as ${label}`, icon, body: { do: "add", kind: value } });

async function offer(rows) {
  const { offers, assets, kinds } = await get("/tiles/new");
  const all = kinds.flatMap(({ options }) => options);
  const same = (group) => ({ ...group, options: group.options.map((option) => ({ ...option, body: { do: "match", asset_id: option.value } })) });
  const pick = (button, { label, body }) => sayWhat(button.closest("[data-item]"), body, body.do === "match" ? `Same as ${label}` : label);
  const groupsOf = ({ alike, kind }) => [
    { options: [add(all.find(({ value }) => value === kind))] },
    ...assetGroups(assets, alike).map(same),
    { heading: "Add as something else", options: all.filter(({ value }) => value !== kind).map(add) },
  ];
  new Picker({
    id: OFFERS, label: "What it is here", root: document, host: document.body, wide: true, pick,
    offer: (button) => {
      const row = button.closest("[data-item]"), body = chosen.get(row);
      return { value: body.asset_id ?? `add-${body.kind}`, groups: groupsOf(offers[row.dataset.service]) };
    },
  });
  for (const row of rows) {
    const found = offers[row.dataset.service], button = row.querySelector(".select");
    if (!found) continue;
    row.querySelector(".tiles-about").textContent = found.about;
    const options = groupsOf(found).flatMap((group) => group.options);
    pick(button, options.find(({ value }) => value === (found.match ?? `add-${found.kind}`)));
    button.disabled = false;
  }
}

const fresh = document.querySelectorAll("[data-item][data-service]");
if (fresh.length) offer(fresh).catch(toastError);
