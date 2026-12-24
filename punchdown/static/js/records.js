/* What can be done to a record on its page and in the trash: pin it, delete
 * it with Undo, bring it back, remove it for good. */
import { api } from "../ui/js/api.js";
import { ask } from "../ui/js/ask.js";
import { reloadWith, toast, toastError } from "../ui/js/toast.js";

const UNDO_KEY = "undo-delete";

function pin(button) {
  const on = button.getAttribute("aria-pressed") !== "true";
  api(button.dataset.pin, { pinned: on })
    .then(() => location.reload()) // the sidebar lists it, or no longer does
    .catch(toastError);
}

// The page it was on is gone, so Undo is offered on the list it leads to.
async function remove(button) {
  try {
    await api(`${button.dataset.delete}/delete`);
    sessionStorage.setItem(UNDO_KEY, JSON.stringify({ path: button.dataset.delete, name: button.dataset.name }));
    location.assign(document.querySelector(".topbar-back").href);
  } catch (err) {
    toastError(err);
  }
}

function offerUndo() {
  let gone = null;
  try {
    gone = JSON.parse(sessionStorage.getItem(UNDO_KEY));
    sessionStorage.removeItem(UNDO_KEY);
  } catch { /* nothing was deleted */ }
  if (gone) toast(`${gone.name} is in the trash`, "Undo", () => restore(gone.path));
}

function restore(path) {
  api(`${path}/restore`).then(({ url }) => location.assign(url)).catch(toastError);
}

async function purge(button) {
  const yes = await ask({ title: `Delete ${button.dataset.name} for good?`, text: "This can't be undone.", action: "Delete", danger: true });
  if (yes) api(`${button.dataset.purge}/purge`).then(() => location.reload()).catch(toastError);
}

async function emptyTrash() {
  const yes = await ask({ title: "Empty the trash?", text: "Everything in it is deleted for good.", action: "Empty the trash", danger: true });
  if (yes) api("/trash/empty").then(() => reloadWith("The trash is empty")).catch(toastError);
}

const ACTIONS = {
  "button[data-pin]": pin,
  "[data-delete]": remove,
  "[data-restore-record]": (button) => restore(button.dataset.restoreRecord),
  "[data-purge]": purge,
  "#trash-empty": emptyTrash,
  "[data-print]": () => window.print(),
};

document.addEventListener("click", (event) => {
  for (const [selector, act] of Object.entries(ACTIONS)) {
    const button = event.target.closest(selector);
    if (button) { act(button); return; }
  }
});
offerUndo();
