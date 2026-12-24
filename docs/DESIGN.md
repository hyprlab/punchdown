# Design system

The interface comes from Hyprfeed's "electric editorial" design: Inter
everywhere, true neutral greys, and one accent color spent sparingly. Most of
it is the UI kit (below), which every Hyprlab app shares. It is hand-written
CSS linked in a fixed order: the kit's `tokens` (the fonts and every token),
`base` (the reset, type, icons and controls), `shell` (the shell, topbar and
menus), `sidebar` (the sidebar and its drawer), `dialogs` (modals, the
slideout, toasts), `settings` (the settings window and its controls) and
`pages` (sign-in, setup, errors), then the app's own: `records` (the list, an
open record and the topbar's modes) and `settings` (this app's settings
sections). Each file's rules may override the ones before it. Icons are
inline SVG, drawn by `{{ icon("name") }}` from `icons.py`.

## The UI kit

The look and behavior the Hyprlab apps share are one kit, kept here and copied
into each app made from the template. It is changed only here, never in an
app, so a fix to the sidebar or the settings window reaches every app at once.

| Part | What it holds |
| --- | --- |
| `static/ui/css/` | The kit's stylesheets, each inside `@layer kit`, and `gallery.css`, linked by the gallery alone |
| `static/ui/js/` | `kit.js` (theme, sidebar drawer, dialogs, settings window, menus, popovers) and the modules an app imports from it: `api`, `dom`, `toast`, `dialogs`, `restore`, `ask`; `gallery` and `palette` for the gallery |
| `static/ui/fonts/` | Inter Variable |
| `templates/ui/` | `head.html` (the stylesheets and the theme script), `sidebar.html` (the sidebar's head, foot and menu button), `settings.html` (the settings window), `dock.html` (`dock_button()`), `popover.html` (`popover()`), `buttons.html`, and `gallery.html` with a template per section in `gallery/` |
| `static/ui/kit.json` | The kit's version, the Punchdown commit an app's copy came from, and every file's checksum |
| `tests/test_ui_kit.py` | Fails when a kit file no longer matches `kit.json`: in an app, a copy edited there; here, a change not yet stamped |

**An app's own styles win.** Every kit rule sits in the `kit` cascade layer
and an app's stylesheets are unlayered, so an app overrides the kit by
writing an ordinary rule after it, whatever the specificity. Most
customization is a token such as `--sidebar-w`. The colors are never
overridden (see Tokens).

**What the kit needs from an app:** `static_url()`, `icon()` with the kit's
icon names (close, menu, back, chevron-right, chevron-down, sun, moon,
settings, sign-out), `csrf_token()`, `app_name`, `app_version`,
`partials/mark.html`, and a `current_user` with `display_name`, `name` and
`username`. The account's theme goes in `data-theme-pref` on `<html>` and the
URL that saves a new one in `data-theme-save`. An app's entry module imports
`../ui/js/kit.js` first and calls `restoreDialogs()` last.

**The gallery.** The UI kit button in the dock, or Settings > About > UI kit
gallery (`/ui-kit`, admins only), shows every part of the kit on one page, as
it looks with the app's own styles: the palette in both themes with each text
color's contrast on each surface, the type with its measurements, every icon,
every component in each of its states under its name and classes, the
breakpoints that apply to the window, and the stylesheets in cascade order.
The values are read from the page, so an app's overrides show there too. The
kit's sections are `templates/ui/gallery/`; an app's own come after them, from
`partials/gallery/` and `APP_SECTIONS` in `gallery.py`.
`tests/test_gallery.py` fails when a class in any stylesheet has no specimen
there. Beyond the route, the gallery needs from an app the icons its sections
name (`palette`, `type`, `shape`, `button`, `field`, `tag`, `sidebar`,
`topbar`, `window`, `page`, `layout`) and `ui/js/gallery.js` imported by its
entry module.

**Changing the kit:**

1. Change the files under `static/ui/` or `templates/ui/` here and see it in
   this app, in the gallery and with the visual baselines. A new component
   gets a specimen in the gallery.
2. `tools/ui-kit.py stamp` records the new checksums; `--version X.Y.Z` when
   it should be announced as a new kit version.
3. Commit and push. Then `tools/ui-kit.py sync` copies the kit as it is on
   `origin/main` into every app checked out under `~` that has one. In each it
   refuses a copy edited there, runs the app's tests, and commits only the
   kit's files (`chore(ui): sync the UI kit X.Y.Z`). `tools/ui-kit.py status`
   shows which apps are behind.

An app made with `tools/init-project.sh` starts with the kit as it is in this
checkout, its commit recorded, and without the sync tool, which only Punchdown
runs.

## Principles

- **One window floats.** Settings is the only dialog over the page.
  Anything to read (a record, search results) is shown in the content pane,
  in the list's place, with its controls in the topbar; anything to write
  opens in the slideout down the right edge, beside what it changes.
- **The accent is scarce.** It marks the brand, new items, and the active
  state (the current nav row, chip, focused field). Used anywhere else it
  stops meaning anything.
- **Surfaces carry the hierarchy**, not borders and shadows: `--bg` for the
  page, `--panel` for the sidebar and quiet containers, `--surface` for cards
  and dialogs, `--field` for inputs.
- **Motion explains where something went.** An open record rises a little
  into the content pane. The record form slides in from the right and leaves
  the same way. Every
  animation is off under `prefers-reduced-motion`.
- **A popover points at what opened it.** A menu, a tooltip or a passing
  tip ("Copied") sits 8px below its control with a triangle at the control's
  center joining the two, drawn in the popover's own fill and border and
  clear of its rounded corners.
- **Nothing shifts.** List rows keep their grid cells when a marker hides; the
  settings window keeps its size between sections; the scrollbar gutter is
  reserved so opening a dialog doesn't move the page.
- **Self-contained.** Inter is embedded, icons are inline SVG, and nothing is
  loaded from a CDN. Turnstile, when enabled, is the browser's only
  third-party request.

## Tokens

Set on `:root` and per theme on `html[data-theme="light"|"dark"]`.

| Token | Use |
| --- | --- |
| `--accent`, `--accent-ink` | The brand color and text on it: slate with white text in the light theme, yellow with near-black text in the dark. The only brand values in the kit. |
| `--wash`, `--accent-glow` | The accent at 10% and 35%, worked out from `--accent`: the focus ring's halo and the mark's glow |
| `--bg`, `--panel`, `--surface`, `--field` | The four surface levels |
| `--ink`, `--muted`, `--faint` | Text: primary, secondary, tertiary. Each reads at 4.5:1 or better (WCAG AA) on every surface in both themes; a new shade must too |
| `--line`, `--line-strong` | Rules and borders |
| `--selected`, `--hover` | The chosen row in the sidebar, settings and search, and a row under the pointer: greys a step off the panel in both themes, the accent bar alone marking the choice |
| `--tint`, `--pressed` | A control under the pointer and held down: grey over whatever it sits on. Not the accent, whose wash reads as olive on charcoal |
| `--raised`, `--plate` | The chosen side of a segmented control; the grey behind the avatar |
| `--danger-wash` | Behind a destructive control under the pointer |
| `--ease-out` | The curve things settle on: the drawer, the slideout, switches |
| `--scrim` | Behind dialogs and the mobile sidebar |
| `--danger` | Destructive actions and errors; lighter in the dark theme, so it reads at 4.5:1 there as well |
| `--radius`, `--radius-sm` | 14px for cards and panels, 10px for controls |
| `--shadow-1`, `--shadow-2` | Resting and raised |
| `--sidebar-w`, `--topbar-h` | Shell dimensions |

Every app uses these colors, the accent included, so the apps look alike;
an app never sets `--accent` or `--accent-ink`. It adds only data colors the
kit has none of, such as a category or a chart series, in a stylesheet of its
own. An app's identity is its mark: redraw it in
`templates/partials/mark.html`.

## Type

Inter Variable, 15px body at 1.55. Headings use heavy weights (750 to 850)
with negative tracking (-0.02em to -0.035em). A field's label is in sentence
case, 13px at 600 in `--ink`. The small labels over a list or a group of
settings are 11px, 650 to 700 weight, uppercase, tracked +0.07em to +0.09em,
in `--muted` or `--faint`.
Long-form text uses `.prose` at 16.5px and 1.72.

## Components

| Class | What it is |
| --- | --- |
| `.btn` + `--primary`, `--quiet`, `--danger`, `--block`, `--xs` | Buttons: bordered on the surface by default, `--primary` filled with the accent for the view's one main action, `--quiet` borderless. A disabled button fades, except a primary, which turns grey; a busy one (`setBusy()`) fades less, a busy primary keeps its color, and its `.btn-busy` label gets a spinner. |
| `.iconbtn` + `--sm`, `--danger`, `.is-busy` | Square icon buttons, filled grey under the pointer, while pressed, while their menu is open (`aria-expanded`) and while on (`aria-pressed`); `.is-busy` spins the icon |
| `.field`, `.field-label`, `.check`, `.switch`, `.hint`, `.form-error` | Form parts. A field outside a `.field` takes `class="input"` (or `select` on a select) and looks the same. A one-line field is 38px tall, level with a button beside it, with 14px text; a select draws the kit's chevron; `aria-invalid="true"` borders a field in red; on touch screens fields use 16px text so iOS doesn't zoom in. `.switch` is an on/off control over a checkbox |
| `.seg` | Segmented control over radio inputs, the chosen one raised on `--raised` |
| `.visually-hidden` | Read by screen readers, not shown |
| `.theme-picker`, `.theme-chip` | Chip-style radio group |
| `.chip`, `.chip--muted`, `.count`, `.count--accent`, `.count--alert`, `.title-chip` | Small labels and counters |
| `.shell`, `.sidebar`, `.sidebar-head/-scroll/-foot` | The layout. The head, dock and foot stay pinned; only the middle scrolls, its rows fading out above the account card and, once scrolled, under the dock. The foot is the account card: an initial on a grey plate, the name over the email, and the theme, settings and sign-out buttons. Under 900px it is a drawer that Escape closes, as does widening the window. |
| `.dock`, `.dockbtn`, `.dock-pair`, `.dockbtn-tip`, `.dockbtn-pip` | The tool dock: icon buttons in a card like the account card, pinned under the wordmark, each naming itself in a tooltip shown at once on hover or focus, its pointer drawn on the button so it stays at the button's center when the tooltips at the dock's ends line up with its edges. Equal widths, a joined pair taking two, a divider in each gap; `.is-active` for the page that is open, a pip for a count. Built with `dock_button()` from `ui/dock.html`; the app's buttons are in `partials/dock.html`. |
| `.navitem`, `.sidebar-label`, `.sidelist`, `.sideitem` | Sidebar rows. `.is-active` adds the `--selected` pill and a short rounded accent bar outside it, halfway to the edge of the sidebar (`--gutter`). Spacing alone sets sections apart, with no rules between them. |
| `.sidebar-section-toggle`, `.sidebar-section-chev` | A section's heading, folding its rows: the label lines up with the rows' icons and the chevron with their counts. The rows slide open and shut, and the fold is kept in the browser and applied before first paint. |
| `.topbar`, `.context-title`, `.topbar-actions` | The sticky, blurred bar over the content |
| `.topbar-list`, `.topbar-search`, `.topbar-record`, `.topbar-back` | The bar's modes, following what the pane shows: the list's title and controls, the search field (`.content.is-searching`), or an open record's way back and actions (`.content.is-reading`) |
| `.searchpill`, `.viewswitch`, `.menu`/`.menubtn`/`.menupop`/`.menuopt`, `.menusep`, `.menuopt--danger` | Topbar controls; a menu drops from its button, a pointer (`.menu.is-open::after`) at the button's center joining the two |
| `.popover`, `.popover-title`, `.popover-actions`, `.is-above`, `.is-left`, `.is-right` | A panel that opens from a button and points at it, for a few lines, a small form or a choice: `popover()` from `ui/popover.html`, opened by any button with `popovertarget`. The browser's own popover, so it opens in the top layer and closes on Escape or a click outside; `popover.js` puts it 8px from its button on the side `side=` asks for (below by default, or above, left or right; `data-side` on the popover), on the opposite side when there is no room, then below or above. It is centered on the button and kept 8px inside the window, its pointer (`--pointer-x` or `--pointer-y`) at the button's center and facing it. Up to 320px wide |
| `.card`, `.row`, `.kicker`, `.new-dot`, `.pinbtn`, `.is-done` | Records as cards or list rows |
| `.empty`, `.pager`, `.pager-end` | Empty states and paging |
| `.modal`, `.modal--wide`, `.modal-head`, `.modal-body`, `.modal-foot` | Dialogs, built on `<dialog>`. A tall one scrolls its body while the head and foot stay put. A dialog that must stay open (unsaved changes) cancels the `closing` event it gets before any way of closing it. `ask()` from `ask.js` is the kit's question before an action that can't be undone, in place of the browser's `confirm()` |
| `.settings`, `.settings-nav`, `.settings-navitem`, `.settings-head`, `.settings-pane` | The settings window, from `settings_window()` in `ui/settings.html`: a rail of sections beside the chosen one; on phones a list that slides into each section. The window fires `settings:pane` with the section's id each time one comes into view, so a section can load what it shows only when it is seen |
| `.slideout`, `.field--grow` | The record form: a full-height panel down the right edge, over the topbar, 40% of the window (the full width on phones), whose notes take the height left. Its head lines up with the topbar's rule. Its dialog carries `data-exit` for the exit animation. |
| `.record-view`, `.record-title`, `.record-meta`, `.prose` | An open record in the content pane, in a 700px column |
| `.toast`, `.toast--error`, `.toast-action` | Confirmations under the topbar, with an optional action such as Undo: a dark pill in the light theme, a raised charcoal one with the action in the accent in the dark, and a red one for an error in each. A plain one stays 2.6 seconds, an error 5 and an Undo 8; one raised in a dialog stays when the dialog closes |
| `.about`, `.about-updates`, `.about-links` | The About section: one left-aligned column of the mark, name, version, license and credit, the update check (admins only), and links to the release notes, the source and the issues |
| `.auth-card`, `.auth-mark`, `.flash`, `.wizard`, `.wiz-*`, `.error-code` | Sign-in, setup and error pages: an open, left-aligned column on the page with no card around it, the mark large over the name and the tagline, white fields |
| `.ptr` | Pull to refresh on touch devices |

## Interface rules

- **Everyone can use it.** Every control has a name a screen reader can read
  (visible text, or `aria-label` on an icon button), and every field a label;
  a placeholder is not one. Anything tapped on a phone gets at least 24 px.
- **Errors are shown; success mostly isn't.** A failed action always says what
  went wrong, in a sentence, as an inline form error or an error toast. A
  success toast is for actions whose result is not already visible (a saved
  preference, a deleted record with Undo), not for every click.
- **Undo instead of "Are you sure?"** for anything recoverable. A confirmation
  dialog is kept for what can't be undone: deleting an account.
- **Optimistic, then honest.** A toggle updates at once and rolls back with an
  error toast if the server refuses.
- **Every screen has a URL.** Filters, sort, view, the search and the open
  record are query parameters, and opening a record is a step the browser's
  back button undoes.
- **A reload keeps your place.** Refreshing brings back the dialog that was
  open, as it was: the settings section and its scroll, a half-typed record.
  The search and an open record are in the URL, so they come back too, the
  record at the place it was read to. Every `<dialog>` gets this by default (one with nothing to
  remember simply reopens); `data-restore="off"` opts one out, and a dialog
  with state registers `remember(id, {save, restore})` from `restore.js` in
  its module. Only a reload restores; arriving at the page any other way
  starts clean.
- **Hover only where there is hover.** Hover styles sit inside
  `@media (hover: hover)`, so a finger scrolling past leaves nothing lit.
- **Keyboard first.** Every action on an open record has a key, search opens
  from anywhere, and focus is always visible (`:focus-visible` draws the
  accent outline).
- **Phones get the same app.** Under 900px the sidebar becomes a drawer; under
  700px settings goes full screen as a list of sections, each opening with a
  Back button (Escape goes back too); under 560px the view switch moves into
  settings.
- **American spelling** in everything the interface says.
