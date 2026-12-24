# Design

Punchdown's look is the Hyprlab UI kit's: Inter everywhere, true neutral greys, and one
accent spent sparingly. This page is about the kit's place here and what the app adds to it.

## The UI kit

The tokens, both themes, the controls, the sidebar, the settings window and the dialogs are
shared by every Hyprlab app. They are in `static/ui/` and `templates/ui/`, copied from
Hyprapp (hyprlab/hyprapp) by `tools/ui-kit.py sync` there, and are never edited here:
`tests/test_ui_kit.py` fails when a file no longer matches `static/ui/kit.json`.
The reference for every token and component is Hyprapp's `docs/DESIGN.md`.

The kit is inside a cascade layer and the app's stylesheets are not, so an ordinary rule here
wins over the kit's. The colors, the accent included, are never overridden.

The UI kit button in the dock (`/ui-kit`, admins only) shows every component of the kit and of this
app under its class names. The app's own are in `partials/gallery/`, listed in
`APP_SECTIONS` in `gallery.py`, and `tests/test_gallery.py` fails when a class
in a stylesheet has no specimen there.

## Principles

- **The page is where things are read.** A record, a list, search results: each is a screen with a
  URL in the content pane. Nothing to read opens over the page.
- **The panel is where things are written.** Every form is on the right, beside the page it changes.
  A document's page turns into its live preview meanwhile.
- **Search is always in the same place**, the topbar of every screen, and starts at the same
  point whatever is beside it.
- **There is no dashboard.** The first screen is the documents.
- **Undo, not "Are you sure?"** A question is asked only before what can't be undone.
- **An icon says what kind of thing it is.** Each kind has its own, on a grey plate where it leads.

## What the app adds

| Class | What it is |
| --- | --- |
| `.searchbar` | The search field in the topbar |
| `.card`, `.row`, `.hit` | A record in a list or in the results. The title is the link, stretched over the whole, so its tags can be links too |
| `.tag`, `.subject`, `.asset-chip` | A tag; what a document is about, in a list and on its page |
| `.filters`, `.filter`, `.facet` | Filters over a list, and beside search results |
| `.page`, `.page-main`, `.rail` | A record's page: its column of at most 760px, and the facts and links beside it, or under it when the pane is narrow |
| `.block`, `.quick`, `.fact`, `.login` | A list on the page of an asset; its address and link; its fields; a sign-in |
| `.prose` | Rendered Markdown |
| `.panel`, `.panel-head`, `.panel-body`, `.panel-foot` | The panel: a third column of the shell that can be dragged wider, over the page under 1180px and over everything under 700px |
| `.chips`, `.chipin`, `.suggest` | A field that holds chosen things, and suggestions as one types |
| `.rowset` | A row of small fields a person adds to: addresses, sign-ins |
| `.editor` | The Markdown editor |
| `.label` | A 4 × 1 inch label, in real units |

## Interface rules

- Every control has a name a screen reader can read, and every field a label.
- A failed action says what went wrong, in a sentence, in the form or in an error toast. Success is
  mostly visible, and a toast only says what isn't.
- Hover styles sit inside `@media (hover: hover)`.
- Every animation is off under `prefers-reduced-motion`.
- A reload keeps your place: the open form with what was typed, the settings section, the search.
- American spelling in everything the interface says.
