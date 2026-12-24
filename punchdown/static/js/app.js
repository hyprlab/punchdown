/* Punchdown client: native ES modules, no dependencies, no build step.
 *
 * The UI kit (../ui/js/kit.js: theme, sidebar drawer, dialogs, settings
 * window, menus) sets up first, then the app's own modules. Each module
 * guards on the elements it needs. A feature that nothing else imports
 * (preferences, admin, turnstile, search, paging, pull to refresh, updates,
 * the UI kit gallery) is removed by deleting its module and its line here;
 * records, record-form and record-view are shared. restoreDialogs() runs last, once every dialog
 * has registered what it remembers across a reload. Every module URL is
 * versioned by the import map in base.html, so a redeploy is never served
 * from a stale cache.
 */
import "../ui/js/kit.js";
import "./preferences.js";
import "./admin.js";
import "./turnstile.js";
import "./records.js";
import "./record-form.js";
import "./record-view.js";
import "./search.js";
import "./paging.js";
import "./pull-to-refresh.js";
import "./updates.js";
import "../ui/js/gallery.js";
import { restoreDialogs } from "../ui/js/restore.js";

restoreDialogs();
