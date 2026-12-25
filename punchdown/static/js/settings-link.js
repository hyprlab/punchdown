/* A link into the settings window from a page without one (the setup wizard),
 * or from anywhere as an address: /?settings=import. The address goes back to
 * the page's own, so a reload is left to what restore.js remembers. */
import { openDialog } from "../ui/js/dialogs.js";

export function openLinkedSettings() {
  const here = new URL(location.href);
  const section = here.searchParams.get("settings");
  if (section === null) return;
  here.searchParams.delete("settings");
  history.replaceState(history.state, "", here);
  openDialog("settings-modal", section);
}
