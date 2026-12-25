/* Settings > Backups: making, restoring and deleting them. */
import { api, setBusy } from "../ui/js/api.js";
import { ask } from "../ui/js/ask.js";
import { formError } from "../ui/js/dom.js";
import { reloadWith, toast, toastError } from "../ui/js/toast.js";
import { sendFile } from "./files.js";

const make = document.getElementById("backup-make");
const file = document.getElementById("backup-file");
const address = (name) => `/admin/backups/${name}`;

make?.addEventListener("click", () => {
  setBusy(make, true);
  api("/admin/backups").then(() => reloadWith("Backed up")).catch((err) => { setBusy(make, false); toastError(err); });
});

file?.addEventListener("change", () => {
  const problem = document.getElementById("backup-error");
  formError(problem);
  toast("Checking the file…");
  sendFile("/admin/backups/upload", file.files[0])
    .then(async ({ name, when }) => {
      if (!await restore(name, when)) reloadWith("Not restored. The file is in the list.");
    })
    .catch((err) => formError(problem, err.message));
  file.value = "";
});

document.querySelectorAll("[data-backup]").forEach((input) => {
  input.addEventListener("change", () => {
    api("/admin/backups/schedule", { [input.dataset.backup]: input.value }).then(() => toast("Saved")).catch(toastError);
  });
});

// Whether the person said yes.
async function restore(name, when) {
  const yes = await ask({
    title: `Go back to ${when}?`,
    text: "Everything here is replaced by what the backup has, the accounts too. What is here now is backed up first, so you can come back to it.",
    action: "Restore",
    danger: true,
  });
  if (yes) {
    toast("Restoring…");
    api(`${address(name)}/restore`).then(() => reloadWith("Restored")).catch(toastError);
  }
  return yes;
}

async function remove(row) {
  const yes = await ask({ title: "Delete this backup?", text: `From ${row.dataset.made}. This can't be undone.`, action: "Delete", danger: true });
  if (yes) api(`${address(row.dataset.backupName)}/delete`).then(() => reloadWith("Backup deleted")).catch(toastError);
}

document.getElementById("backup-list")?.addEventListener("click", ({ target }) => {
  const row = target.closest("[data-backup-name]");
  if (target.closest("[data-backup-restore]")) restore(row.dataset.backupName, row.dataset.made);
  else if (target.closest("[data-backup-delete]")) remove(row);
});
