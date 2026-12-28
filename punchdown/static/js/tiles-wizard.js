/* Settings > Tiles, connecting: from the link to every service matched with
 * something here, added or skipped. The server suggests, the person looks at
 * each match, and nothing is written before the last step. */
import { api, get } from "../ui/js/api.js";
import { reloadWith, toast, toastError } from "../ui/js/toast.js";
import { byId, plural } from "./csv-draw.js";
import { assetGroups, Picker } from "./picker.js";
import { drawCheck, drawDone, drawKind, drawMatches, drawNew, drawNewSum, drawRow, drawSum, fold, isMatch, KINDS, kindsOf, NEW, RECORDS, SKIP } from "./tiles-draw.js";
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
    service.choice = service.match ?? SKIP;
    service.seen = !service.match;
  }
  drawMatches(review);
  byId("tiles-way-tiles").value = review.ways.tiles;
  byId("tiles-way-here").value = review.ways.here;
  return "match";
}

const serviceOf = (target) => {
  const id = target.closest("[data-service]")?.dataset.service;
  return review.services.find((service) => service.id === id);
};

// Changes services and what is said of them.
function put(services, change) {
  for (const service of services) {
    Object.assign(service, change);
    drawRow(byId("tiles-matches").querySelector(`[data-service="${CSS.escape(service.id)}"]`), service, review);
  }
  drawSum(review.services);
  wizard.relabel();
}

// Done with, a group makes room for the next.
function allRight(group) {
  put([...group.querySelectorAll("[data-service]")].map(serviceOf), { seen: true });
  fold(group, false);
  const following = group.nextElementSibling ?? group;
  if (following !== group) fold(following, true);
  following.querySelector(".tiles-fold").focus({ preventScroll: true });
}

// Something here is one service at most: chosen for another, it leaves the first.
function choose(service, choice) {
  const before = review.services.find((each) => each !== service && isMatch(each) && each.choice === choice);
  if (before) toast(`${before.name} is skipped now`);
  put(before ? [before] : [], { choice: SKIP, seen: true });
  put([service], { choice, seen: true });
}

function offerRecords(button) {
  const service = serviceOf(button), kind = kindsOf(review).find(({ value }) => value === service.kind);
  const taken = new Map(review.services.filter((each) => each !== service && isMatch(each)).map(({ choice, name }) => [choice, name]));
  return {
    value: service.choice,
    groups: [
      { options: [{ value: SKIP, label: "Skip", icon: "close" }, { value: NEW, label: "Add a new record", hint: kind.label, icon: "plus" }] },
      ...assetGroups(review.assets, service.alike, taken),
    ],
  };
}

function offerKinds(button) {
  const service = serviceOf(button);
  return { value: service.choice === SKIP ? SKIP : service.kind, groups: [{ options: [{ value: SKIP, label: "Skip", icon: "close" }] }, ...review.kinds] };
}

function pickKind(button, value) {
  const service = serviceOf(button);
  put([service], value === SKIP ? { choice: SKIP } : { choice: NEW, kind: value });
  drawKind(button.closest("[data-service]"), service, review);
  drawNewSum(adding().length);
}

// ———— Trying it, and making it ————

function plan() {
  return {
    matches: Object.fromEntries(review.services.map(({ id, choice }) => [id, choice])),
    kinds: Object.fromEntries(adding().map(({ id, kind }) => [id, kind])),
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
    drawNew(rest, review);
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
    if (!wizard.window.open) reloadWith("Connected to Tiles");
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
    begin: () => {
      const again = wizard.at === "done" || (connected && !review);
      wizard.open(connected && !review ? "match" : again ? "connect" : wizard.at);
      if (again && connected) wizard.busily(read);
    },
  });
  byId("tiles-link").addEventListener("keydown", (event) => { if (event.key === "Enter") FORWARD.connect(); });
  const { slide } = wizard;
  new Picker({ id: RECORDS, label: "What it is here", root: slide, host: slide, wide: true, offer: offerRecords, pick: (button, { value }) => choose(serviceOf(button), value) });
  new Picker({ id: KINDS, label: "What it is", root: slide, host: slide, offer: offerKinds, pick: (button, { value }) => pickKind(button, value) });
  byId("tiles-matches").addEventListener("change", ({ target }) => {
    const { checked } = target, service = serviceOf(target);
    if (service?.match) put([service], { seen: checked });
    else if (service) put([service], { choice: checked ? NEW : SKIP });
    else put(review.services.filter(({ match, choice }) => !match && choice === (checked ? SKIP : NEW)), { choice: checked ? NEW : SKIP });
  });
  byId("tiles-matches").addEventListener("click", ({ target }) => {
    const group = target.closest("[data-group]"), toggle = target.closest(".tiles-fold");
    if (toggle) fold(group, toggle.ariaExpanded !== "true");
    else if (target.closest("[data-all]")) allRight(group);
  });
  byId("tiles-undo").addEventListener("click", ({ target }) => {
    target.disabled = true;
    api("/admin/tiles/undo", { batch: report.batch }).then(({ count }) => {
      byId("tiles-done").textContent = `Undone. ${plural(count, "record")} moved to the trash. The matches stay.`;
      target.hidden = true;
      byId("tiles-see").hidden = !wizard.inGuide;
    }).catch(toastError).finally(() => { target.disabled = false; });
  });
}
