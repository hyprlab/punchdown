# Architecture

One Flask process, SQLite in one volume, server-rendered HTML, and native
JavaScript modules with no build step. This page is how the pieces fit and why.

## Layout

```
punchdown/
  __init__.py      __version__ and create_app(), which wires the modules below
  config.py        every environment variable, each with a working default
  models.py        accounts and settings, and the runtime settings helpers
  library.py       the library's models: Asset, Document, Tag, Link, Credential, Upload, Artwork
  catalog/         every kind of hardware and software, and its fields
  database.py      how every SQLite connection is set up
  migrations.py    migrate(): the guarded schema steps
  shell.py         page(): the sidebar and settings around every screen, or the pane alone
  listing.py       one page of a list: order, view and paging, read from the URL
  main.py          the dashboard: what runs where, what is new, due or not written about
  documents.py     the list of documents, and a document's page, form, preview and saving
  numbering.py     asset tags: the scheme, and the next number for new hardware
  drives.py        a drive as a row in the form and a line of text in the record; maps.py, a port
  offers.py        what the forms offer to pick, so little is typed
  hostname.py      a name as a hostname
  assets.py        hardware and software: lists, pages, forms, sign-ins
  asset_form.py    reading and checking what that form sends
  saving.py        what every change ends with: version, links, search index, tags
  records.py       pin, trash, restore, remove for good
  markdown.py      Markdown to HTML; markdown_rules.py has this app's own syntax
  links.py         [[links]] and what links here
  tagging.py       tags; tags.py has their pages
  query.py         reading what is typed in search
  index.py         the full-text index
  search.py        running a query; find.py has its page and the suggestions
  vault.py         the passwords' key and encryption
  files.py         files put in documents, and photos
  artwork.py       icons people choose: searching for one, keeping it, uploads
  icon_library.py  asking Iconify and Dashboard Icons, and what is kept of their answers
  svg.py           a library's drawing made safe; pictures.py reads what people upload
  labels.py        4 x 1 inch labels; brand.py has the owner and logo, pdf.py the PDF
  hyprvolt/        reading a Hyprvolt library and making records of it
  spreadsheet/     reading a CSV file, matching its columns, making records of it
  imports.py       trying and making an import of either
  tiles/           matching services in Tiles with assets, and keeping both in step
  auth.py          sign in, sign up, sign out
  throttle.py      counting wrong passwords, and asking someone signed in for theirs again
  setup.py         the first-run wizard and the gate that sends a fresh install to it
  guide.py         the setup guide after it: a step for each part of the library, for guide.js
  account.py       a person's own preferences and password
  admin.py         instance settings, registration, users and their roles
  encryption.py    a copy of the passwords' key, putting one back, who looked at what
  backups.py       making, keeping and restoring backups; backup_files.py is the archive
  api/             the REST API, the MCP server and their tokens
  security.py      the session CSRF token, who may do what, response headers
  errors.py        JSON errors for the API, error pages for people
  validation.py    reading a JSON body, the shared checks, refusing in words
  templating.py    template globals and filters; icons.py and icons_kinds.py the icons
  turnstile.py     Cloudflare Turnstile: its keys, the challenge check, its admin routes
  updates.py       the check for a newer release, on GitHub
  health.py        /healthz
  cli.py           flask commands: create-user, reset-password, backup, reindex, turnstile
  worker.py        the periodic work and the thread that runs it
  background.py    starting such a thread once, in one of the processes
  sanitize.py      allowlist HTML sanitizer, stdlib only
  static/ui/       the UI kit, shared by every app: css, js, fonts, kit.json
  static/css/      the app's own styles
  static/js/       one module per feature, app.js imports them and the kit's
  templates/ui/    the UI kit's templates: the head, sidebar, settings window
  templates/       the screens; panels/ the forms, partials/ what they share
tools/             release and repository tooling, and the checks (check.sh)
tests/             pytest; tests/browser drives the app in Chromium
```

`run.py` is the development server. Production runs gunicorn against
`punchdown:create_app()`.

## The library

Two kinds of record: a **document**, which is a title and Markdown, and an **asset**,
which is a piece of hardware or software. A document is about any number of assets. An
asset can run on another, so a server's page also leads to the documents about
its virtual machines and services. Tags go on both, and `network/vlan` is
inside `network`.

An asset's kind comes from `catalog/`, where a kind is a name, an icon and a list of
fields. The form, the page, the search index and the importer are all built from that one description,
so a new kind or field is one line and no migration: values are stored as JSON in
`Asset.details`. What several kinds share and search has to reach on its own (name, addresses,
what it runs on, sign-ins) has columns or tables.

Every save goes through `saving.saved()`: it raises the version, finds the links and
tags in the text, and writes the index rows of the record and of whatever mentions it.
A second save from an old version is refused with a 409, which the form turns into a
question.

## Where code goes

| A change | Goes in |
| --- | --- |
| A route | The blueprint for its concern: `documents.py`, `assets.py`, `records.py` (what both have), `tags.py`, `find.py`, `labels.py`, `files.py`, `imports.py`, `tiles/routes.py`, `tiles/settings.py`, `account.py`, `admin.py`, `backups.py`, `encryption.py`, `auth.py`, `setup.py`, `guide.py`, `turnstile.py`, `updates.py`, `health.py`. A new blueprint joins `BLUEPRINTS` in `__init__.py`; a new route, `tests/snapshots/routes.txt` |
| A model, processor or graphics card to choose | `catalog/models/`, one a line under its `[Maker]`; `catalog/makes.py` searches them |
| How a name becomes a hostname | `hostname.py` and, while typing, `hostname.js` |
| What a field offers to pick | `catalog/popular.py`; from the rest of the form, `derive.js` and `DERIVED` in `offers.py` |
| A kind of hardware or software, or a field of one | `catalog/hardware.py` or `catalog/software.py`; its icon in `icons_kinds.py`. A date to be ready for is a field with `due=True`, and the dashboard says when it is near |
| A search filter | `OPERATORS` in `query.py`, its condition in `search.py`, its line in `search_operators()` in `find.py` |
| Markdown syntax | `markdown_rules.py`, drawn in `markdown.py`, shown in `markdown_guide.py` |
| Something Hyprvolt exports | `hyprvolt/shapes.py` for a type or column, `hyprvolt/sections.py` for what becomes text |
| What a spreadsheet's column can be called | `RULES` in `spreadsheet/names.py`; other words for a kind or an option, `spreadsheet/values.py` |
| Something Tiles and this app both keep | `tiles/fields.py`: reading it off each side, writing it, and its name in `LABELS` |
| What tells that a service is an asset | `tiles/marks.py` for reading it, `tiles/matching.py` for what it counts |
| A model or a column | `library.py`, or `models.py` for accounts and settings; a column on an existing table also needs a migration step |
| A migration step | The end of `migrate()` in `migrations.py`, inside its `fmt: off` fence |
| A validation rule or refusal | `validation.py` when more than one route checks it; the route's module otherwise |
| A per-user setting | See "Code" below; `infinite_scroll` is the worked example |
| An admin setting | `INSTANCE_SETTINGS` in `admin.py` (see "Code" below) |
| A settings section | A row in `settings_sections` in `partials/settings.html`, and `partials/settings/<id>.html` |
| Something to show | A screen: a template that extends `shell`, rendered with `shell.page()`, its controls in the topbar. Never a floating dialog; only Settings and the setup guide float |
| A form | The kit's panel, beside the page: a template in `templates/panels/`, opened by anything with `data-panel="<url>"`; its behavior registered with `onForm()` from `static/js/panel.js` |
| An icon of the app's own | `icons.py`, drawn with `{{ icon("name") }}`. A record's is `{{ icon(record.icon) }}`: its kind's, or the address of the one chosen |
| A place to search for icons | `SOURCES` in `icon-sources.js`, its tab in `partials/chooser.html`, and `icon_library.py` if it is somewhere new |
| A wizard in Settings | `Stepper` in `steps.js`, its steps in a `step_panel` from `partials/step_panel.html`. A button with `data-steps="<prefix>"` in the setup guide opens it there |
| A step of the setup guide | `STEPS` in `guide.py`, what it needs in `CONTEXT`, its template in `templates/guide/` |
| Picking one thing from a long list | `Picker` in `picker.js`, a popover with a search that puts the likeliest first |
| A JavaScript feature | One module in `static/js/` that guards on its own elements, imported by `app.js` |
| A style | The app's own stylesheet for its part in `static/css/`: `shell`, `lists`, `page`, `pictures`, `prose`, `panel`, `labels`, `settings`, `import`, `tiles`, `guide` (linked after the kit's) |
| A change to the shared look | Hyprapp, never here ([DESIGN.md](DESIGN.md#the-ui-kit)) |
| A template global or filter | `templating.py` |
| A request guard or header | `security.py`; error pages in `errors.py` |
| Periodic work | `_work()` in `worker.py` |
| Something scripts and assistants can do | One `Operation` in `api/operations.py`, which is a REST route and an MCP tool at once |
| A command | `cli.py` |
| A test | `tests/test_<concern>.py`; behavior in the browser in `tests/browser/`; a deliberate new look, `UPDATE_BASELINES=1 tools/browser-tests.sh` and commit the screenshots |

The sizes are enforced, not hoped for: no file over 300 lines of Python,
JavaScript or CSS or 200 of a template, no function over 50 lines or
complexity 10, no block repeated in two places. `tools/check-code.py` checks
them on every commit and in CI ([CONTRIBUTING.md](CONTRIBUTING.md#checks)).

## Decisions

**One gunicorn worker, eight threads.** The background thread must start
exactly once, and SQLite is happiest with one writing process. Threads carry
the concurrency. If the app outgrows that, the answer is moving the background
work to its own container, not adding web workers against one SQLite file.

**SQLite in WAL mode.** Readers don't wait for the writer, and
`busy_timeout` makes a writer wait for the lock instead of failing. Foreign
keys are switched on, which SQLite leaves off by default. The sqlite3
driver's own transaction handling is turned off on connect and SQLAlchemy
emits `BEGIN` itself, because the driver's way breaks savepoints: releasing
one would commit it. So `db.session.begin_nested()` rolls back as it should.

**No migration framework.** Schema changes are steps in `migrate()` in
`migrations.py`: an `ALTER TABLE` guarded by a column check, run at every boot,
safe to run twice. New steps go at the end and old ones are never edited, not
even by the formatter, which is fenced off from them. It is enough for a
database that lives on one machine, and a deployment stays
`docker compose up -d` with nothing to remember.

**Server-rendered HTML, native JavaScript modules.** Jinja renders pages; the
modules in `static/js/` and the kit's in `static/ui/js/` handle what would
be worse as a page load. Paging, search and the
live preview ask the server for the same HTML a page load gets (`?partial=1`, `/docs/preview`)
and put it in place, so there is one renderer, not two that drift apart. Nothing is
compiled, so what is in the repository is what runs. A module imports another
by a relative path, which carries no version, so `base.html` renders an import
map that sends each module's URL to its `static_url()` version, and
`modulepreload` links that fetch the whole graph at once.

**Full-text search in SQLite.** An FTS5 table holds a row for each live record, and a
document's row includes the names and tags of what it is about, which is how
"pve1 backup" finds a page that never says pve1. It is written with each
save in the same transaction; `flask reindex` makes it again from nothing.

**Links by name.** `[[pve1]]` is stored as typed, so a document stays plain Markdown.
Renaming a record rewrites the links to it.

**The search text is the whole state.** The filters beside the results only add to or
take from it, so a search is a URL and every filter can be typed.

**Passwords apart from their key.** They are encrypted with Fernet under a key that is a file
or an environment variable, never a row, so a copy of the database alone gives
nothing away. They are never rendered into a page: a button asks for one.

**One table of operations.** The REST API and the MCP server offer the same things, each described
once with its arguments. Both save through the same functions as the forms, so a record is checked, tagged,
linked and indexed the same way whoever writes it.

**MCP without a library.** No tool needs a stream or a session, so the server is one route that answers
JSON. It speaks the stateless protocol of 2026-07-28 and the older ones that begin with `initialize`.

**A restore copies into the open database.** SQLite's backup API writes page by page under its own locks,
so nothing has to stop. Then the same steps run as at a start, which brings an older backup up to date.

**A trial import is a real one, undone.** Checking a file runs the whole import and rolls it
back, so what the check reports is what the import does. The browser keeps the file and sends it
again to save. Each record remembers where it came from (`origin`), which is what
makes a second import from Hyprvolt add only what is new, and what undoing a spreadsheet goes by.

**Session CSRF, not an extension.** A token in the session goes back as a
hidden `_csrf` field from forms and an `X-CSRF` header from `fetch`, compared
with `secrets.compare_digest`. One `before_request` covers every mutating
method.

**JSON errors for the API, pages for people.** A request that sent `X-CSRF`,
a JSON body, or prefers JSON gets `{"error": "..."}`; anything else gets the
error page. The client shows `error` as written, so it is written for a person.

**Two kinds of setting.** Environment variables are fresh-install defaults.
Anything an admin changes while the app runs is a row in `settings`, and the
stored value wins. A compose file can move between machines without carrying
one machine's choices with it.

**Preferences on the account.** Theme, default view and infinite scroll are
columns on `User`, so they follow the person to another browser. The theme is
applied by an inline script in `<head>` before first paint, or the page flashes
the wrong one.

**The first account is the admin.** No seeded account, no default password.
While the instance has no users every request goes to `/setup`.

**Tiles is asked, and never asks.** Only one side of the connection needs to reach the other, and
Tiles needs no account here. For each field, `TilesLink` keeps what the two last agreed on, so a round
can tell which side changed. When both did, neither wins by itself: it waits on the Tiles page, as do
new and removed services and anything that would empty a field. A change sent to Tiles says what was
there before, so one made in the meantime is refused and read again.

**The changelog is the single record.** A release's notes on GitHub are drafted
from its section of `CHANGELOG.md`, and the About section links to them, so the
app carries no copy. GitHub is asked for a newer release only when an admin
presses Check for updates.

## A request

1. `ProxyFix` rewrites the client address and scheme, if `TRUST_PROXY` is set.
2. `steer_to_setup` sends everything to `/setup` while there are no users.
   Static files and `/healthz` are exempt.
3. `check_csrf` rejects a mutating request without the session token.
4. The route runs; `@login_required` covers everything but the auth pages,
   the wizard and `/healthz`, and `@admin_required` the admin routes. A
   signed-out API call gets a JSON 401, a signed-in one that isn't an admin's
   a 403, as does an account that only reads when it tries to change something. A route refuses a request with `refuse()`, which answers
   `{"error": "..."}`.
5. `headers` adds `no-store` to HTML (the back button must never show records
   that have since changed) and the security headers.

## Where state lives

| | |
| --- | --- |
| `DATA_DIR` (`/data` in Docker, `./var` locally) | The SQLite database, the generated `.secret_key` and `secrets.key`, `uploads/`, and `icon-cache/`, which can be deleted at any time |
| `users` | Accounts and per-user preferences |
| `artwork` | A copy of every icon someone chose, and uploaded icons |
| `tiles_links`, `tiles_items` | Which service in Tiles is which asset, with what both last held; what waits for someone and the latest changes |
| `settings` | Instance settings an admin changes at runtime |
| The session cookie | The signed-in user and the CSRF token |
| The browser's storage | Drafts of what isn't saved (never a password), the panel's widths, folded sidebar sections |

Backing up the app is backing up `DATA_DIR` (see
[DOCUMENTATION.md](DOCUMENTATION.md#backups)).
