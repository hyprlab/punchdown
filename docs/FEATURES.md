# Features

Everything Punchdown starts with. The [README](../README.md) has the short
version, and [DOCUMENTATION.md](DOCUMENTATION.md) covers installing and
running it.

**Contents**

- [The shell](#the-shell)
- [Accounts and the admin panel](#accounts-and-the-admin-panel)
- [The worked example](#the-worked-example)
- [Operations](#operations)
- [The release machinery](#the-release-machinery)
- [Checks that keep the code's shape](#checks-that-keep-the-codes-shape)
- [Claude Code set up](#claude-code-set-up)

## The shell

- A sidebar with a pinned head and foot, and a content pane under a sticky
  topbar that carries the controls for what the pane shows: the list's search,
  sort and view, a search field, or an open record's actions.
- A slideout form down the right edge, and a two-pane settings window, the
  only window that floats over the page.
- Ctrl/Cmd+K search, with the results in the content pane, and single-key
  shortcuts ([the list](DOCUMENTATION.md#keyboard)).
- Toasts with Undo, and pull to refresh.
- Light and dark themes.
- The design system behind it: tokens, components and interface rules
  ([DESIGN.md](DESIGN.md)).
- A UI kit gallery for admins, from the dock or Settings > About: the palette in both
  themes with its contrast, type, icons and every component in each state,
  named, as the app's own styles draw them.

## Accounts and the admin panel

- Email sign-in, a first-run setup wizard and per-user preferences. There is no
  default account or password.
- A sign-in throttle, and Cloudflare Turnstile on the sign-in and sign-up pages,
  set up from Settings ([Turnstile](DOCUMENTATION.md#turnstile)).
- The first account is the admin. The admin panel manages users and passwords,
  opens or closes registration, and changes instance settings live.
- In Settings > About, an admin can check GitHub for a newer release and anyone
  can open the release notes.

## The worked example

One model, `Item`, wired through everything, so nothing in the shell is wired
to a placeholder:

- A list and a card view over the same records, switched in the topbar, with
  the default a per-user preference.
- A sort menu, and filters in the sidebar with live counts.
- An optimistic toggle (the pin) that rolls back if the server refuses.
- A record opened in the content pane from a card, a search result, or
  `?open=<id>`; the browser's back button returns to the list.
- Search through titles and notes, as `?q=`, its results the same cards
  and rows as the list.
- Delete with Undo instead of a confirmation dialog.
- Paging by "Load more" or infinite scroll, a user preference.
- One form for create and edit, and the JSON API.

## Operations

- gunicorn, and SQLite in WAL mode in one Docker volume.
- Guarded migrations that run by themselves at startup.
- A background worker for periodic work, which can be turned off.
- `/healthz`, used by the image's `HEALTHCHECK`
  ([Health](DOCUMENTATION.md#health)).
- `flask` commands for users and backups
  ([Commands](DOCUMENTATION.md#commands)).
- Settings for running behind a reverse proxy
  ([Behind a reverse proxy](DOCUMENTATION.md#behind-a-reverse-proxy)).

## The release machinery

- Strict SemVer, read from Conventional Commits.
- Beta and stable channels ([RELEASING.md](RELEASING.md)).
- Release notes linked from the About section.
- Commit hooks that keep AI attribution out of the history.
- A documentation checker, `tools/check-docs.py`.

## Checks that keep the code's shape

- ruff.
- Budgets for the size of files and functions.
- A duplicate finder.
- A coverage floor.
- A browser suite with a visual comparison.
- All run by one command (`tools/check.sh`), the commit hook and CI.

## Claude Code set up

- Linked at creation to the shared agent rules (hypragents): a `CLAUDE.md`
  that imports them, the ship and tidy skills, and a check of each edited
  file.
