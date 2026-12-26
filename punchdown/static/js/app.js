/* Punchdown client: native ES modules, no dependencies, no build step.
 *
 * The UI kit (../ui/js/kit.js: theme, sidebar drawer, dialogs, settings
 * window, menus) sets up first, then the app's own modules. Each guards on
 * the elements it needs, and one that nothing else imports is removed by
 * deleting it and its line here. The forms register with panel.js before it
 * reopens what a reload closed. restoreDialogs() runs once every dialog has
 * registered what it remembers, and a link into the settings comes after it. Every module URL is versioned by the
 * import map in base.html, so a redeploy is never served from a stale cache.
 */
import "../ui/js/kit.js";
import "./preferences.js";
import "./account-photo.js";
import "./admin.js";
import "./label-settings.js";
import "./encryption.js";
import "./backups.js";
import "./tokens.js";
import "./turnstile.js";
import "./asset-form.js";
import "./document-form.js";
import { reopenPanel } from "./panel.js";
import "./search.js";
import "./paging.js";
import "./fit.js";
import "./records.js";
import "./copy.js";
import "./lightbox.js";
import "./document-page.js";
import "./attach.js";
import "./tags.js";
import "./tag-settings.js";
import "./import.js";
import "./csv-import.js";
import "./tiles-wizard.js";
import "./tiles.js";
import "./tiles-sync.js";
import "./keys.js";
import "./pull-to-refresh.js";
import "./updates.js";
import { openLinkedGuide } from "./guide.js";
import { openLinkedSettings } from "./settings-link.js";
import { restoreDialogs } from "../ui/js/restore.js";

reopenPanel();
restoreDialogs();
openLinkedSettings();
openLinkedGuide();
