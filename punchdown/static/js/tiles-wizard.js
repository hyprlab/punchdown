/* Settings > Tiles, connecting: from the link to every service matched with
 * something here, added or left out. The server suggests, the person looks at
 * each match, and nothing is written before the last step. */
import { api, get } from "../ui/js/api.js";
import { reloadWith, toast, toastError } from "../ui/js/toast.js";
import { byId, plural } from "./csv-draw.js";
import { drawCheck, drawDone, drawMatches, drawNew, drawRow, drawSum, kindsGiven, NEW, SKIP } from "./tiles-draw.js";
import { Stepper } from "./steps.js";

const opener = byId("tiles-open");
let wizard = null, review = null, report = null;

const adding = () => review?.services.filter(({ choice }) => choice === NEW) ?? [];
const unseen = () => review?.services.filter(({ seen }) => !seen).length ?? 0;

function next(step) {
  if (step === "connect") return { label: "Connect", busy: "Connecting…" };
  if (step === "match") return { label: "Next", ready: !unseen() && review?.services.length > 0 };
  if (step === "check") return { label: "Connect them", busy: "Connecting…" };
  return { label: "Next" };
}

// ———— Matches ————

async function read() {
  review = await get("/admin/tiles/review");
  for (const service of review.services) {
    service.choice = service.match ?? (service.left ? SKIP : NEW);
    service.seen = !service.match;
  }
  drawMatches(review);
  byId("tiles-way-tiles").value = review.ways.tiles;
  byId("tiles-way-here").value = review.ways.here;
  return "match";
}

const rowOf = (id) => byId("tiles-matches").querySelector(`[data-service="${CSS.escape(id)}"]`);

function seen(services, yes = true) {
  for (const service of services) {
    service.seen = yes;
    rowOf(service.id).querySelector("input").checked = yes;
  }
  drawSum(review.services);
  wizard.relabel();
}

// Something here is one service at most: chosen for another, it leaves the first.
function choose(service, value) {
  const id = Number(value), choice = Number.isInteger(id) ? id : value;
  const before = typeof choice === "number" && review.services.find((each) => each !== service && each.choice === choice);
  if (before) {
    Object.assign(before, { choice: NEW, seen: false });
    drawRow(rowOf(before.id), before, review.assets);
    toast(`${before.name} isn't matched any more`);
  }
  service.choice = choice;
  drawRow(rowOf(service.id), service, review.assets);
  seen([service]);
}

const serviceOf = (target) => {
  const id = target.closest("[data-service]")?.dataset.service;
  return review.services.find((service) => service.id === id);
};

// ———— Trying it, and making it ————

function plan() {
  const left = kindsGiven().filter(([, kind]) => kind === SKIP).map(([id]) => id);
  return {
    matches: Object.fromEntries(review.services.map(({ id, choice }) => [id, left.includes(id) ? SKIP : choice])),
    kinds: Object.fromEntries(kindsGiven()),
    differ: byId("tiles-differ").value,
    grouped: byId("tiles-grouped").checked,
  };
}

const ways = () => ({ tiles: byId("tiles-way-tiles").value, here: byId("tiles-way-here").value });

const FORWARD = {
  connect: () => wizard.busily(async () => {
    await api("/admin/tiles/connect", { link: byId("tiles-link").value });
    wizard.stale = true;
    return read();
  }),
  match: () => {
    const rest = adding();
    drawNew(rest, review.kinds);
    wizard.go(rest.length ? "new" : "sync");
  },
  new: () => wizard.go("sync"),
  sync: () => wizard.busily(async () => {
    report = await api("/admin/tiles/bring", { plan: plan() });
    drawCheck(report);
    return "check";
  }),
  check: () => wizard.busily(async () => {
    report = await api("/admin/tiles/bring", { plan: plan(), ways: ways(), save: true });
    wizard.stale = true;
    drawDone(report);
    if (!wizard.modal.open) reloadWith("Connected to Tiles");
    return "done";
  }),
};
const BACK = { new: () => "match", sync: () => (adding().length ? "new" : "match"), check: () => "sync" };

if (opener) {
  const connected = "connected" in opener.dataset;
  wizard = new Stepper({
    prefix: "tiles", opener, next, forward: FORWARD, back: BACK,
    steps: ["connect", "match", "new", "sync", "check", "done"],
    skipped: (step) => (step === "connect" && connected) || (step === "new" && review !== null && !adding().length),
  });
  opener.addEventListener("click", () => {
    const again = wizard.at === "done" || (connected && !review);
    wizard.open(connected && !review ? "match" : again ? "connect" : wizard.at);
    if (again && connected) wizard.busily(read);
  });
  byId("tiles-link").addEventListener("keydown", (event) => { if (event.key === "Enter") FORWARD.connect(); });
  byId("tiles-matches").addEventListener("change", ({ target }) => {
    if (target.matches("select")) choose(serviceOf(target), target.value);
    else seen([serviceOf(target)], target.checked);
  });
  byId("tiles-matches").addEventListener("click", ({ target }) => {
    const group = target.closest("[data-all]")?.closest("[data-group]");
    if (group) seen([...group.querySelectorAll("[data-service]")].map(serviceOf));
  });
  byId("tiles-undo").addEventListener("click", ({ target }) => {
    target.disabled = true;
    api("/admin/tiles/undo", { batch: report.batch }).then(({ count }) => {
      byId("tiles-done").textContent = `Undone. ${plural(count, "record")} moved to the trash. The matches stay.`;
      byId("tiles-see").hidden = target.hidden = true;
    }).catch(toastError).finally(() => { target.disabled = false; });
  });
}
