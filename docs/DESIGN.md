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

The kit changes only in Hyprapp, and the change comes here by itself: `tools/redeploy.sh` starts
with `tools/pull-kit.sh`, which asks the Hyprapp checkout beside this one (or in `$HYPRAPP`) for
the kit as last pushed. A newer one is copied in, tested and committed. If the tests fail it is left
uncommitted to look into. Without a Hyprapp checkout, or offline, the copy stays as it is. The
app ships with its copy, so an instance never needs Hyprapp.

Hyprapp's gallery (`/ui-kit` there) shows every component. Punchdown has no such page: the
gallery's files come with the kit, but nothing here links them and `.dockerignore` keeps
them out of the image.

## Principles

- **The page is where things are read.** A record, a list, search results: each is a screen with a
  URL in the content pane. Nothing to read opens over the page.
- **The panel is where things are written.** Every form is on the right, beside the page it changes.
  A document's page turns into its live preview meanwhile.
- **Search is always in the same place**, the topbar of every screen, and starts at the same
  point whatever is beside it.
- **So is adding**: a plus for a document and the hardware icon for hardware or software, at the
  end of the topbar. On a phone a page's own buttons take their place. There is no tool dock.
- **The dashboard shows the things themselves.** What runs where, as the icons of what is running;
  what was changed lately; the dates that are near; what nothing is written about. The counts are
  one sentence: no tiles of numbers, no boxes of widgets, and a part with nothing to say isn't
  there.
- **Undo, not "Are you sure?"** A question is asked only before what can't be undone.
- **An icon says what kind of thing it is.** Each kind has its own, on a grey plate where it leads.
  One a person chose takes its place everywhere, in the text's color unless it has its own.

## What the app adds

| Class | What it is |
| --- | --- |
| `.searchbar` | The search field in the topbar |
| `.card`, `.row`, `.hit` | A record in a list or in the results. The title is the link, stretched over the whole, so its tags can be links too |
| `.tag`, `.subject`, `.asset-chip` | A tag; what a document is about, in a list and on its page |
| `.filters`, `.filter`, `.facet` | Filters over a list, and beside search results |
| `.page`, `.page-main`, `.rail` | A record's page: its column of at most 760px, and the facts and links beside it, or under it when the pane is narrow |
| `.host`, `.guest` | On the dashboard, something others run on, and the icon of each |
| `.block`, `.quick`, `.fact`, `.login` | A list on the page of an asset; its address and link; its fields; a sign-in |
| `.prose` | Rendered Markdown |
| `.panel`, `.panel-head`, `.panel-body`, `.panel-foot` | The panel: a third column of the shell that can be dragged wider, over the page under 1180px and over everything under 700px |
| `.chips`, `.chipin`, `.suggest` | A field that holds chosen things, and suggestions as one types |
| `.rowset` | A row of small fields a person adds to: addresses, sign-ins |
| `.choice`, `.choices` | A field that is a dropdown, and the popover of things to tick or type in it (`choices.js`, `offers.py`). A field is one of these unless nothing can be offered for it |
| `.picture`, `.logos` | The icon and the photo in a form, and the logos offered for a name |
| `.iconchooser`, `.iconpick` | The window where an icon is chosen, one of the few that float, and an icon in it |
| `.doc-cover`, `.card-cover`, `.gallery` | A document's featured image on its page and card, and its photos |
| `.has-face` | Whatever shows an account that has a photo: its `.avatar` is `--face` in place of the initial |
| `.lightbox` | Photos over the window, to look at closely |
| `.art`, `.photo` | A chosen icon wherever one is drawn, and the photo on a page |
| `.editor` | The Markdown editor |
| `#guide-modal`, `.guide`, `.guide-map`, `.guide-tips` | The setup guide: a window like the settings' with its steps in the rail, a step, the picture of how the library fits together, and what is worth knowing. The forms and the steps of Tiles or an import are in it, in place of the step |
| `.label` | A 4 × 1 inch label, in real units |

## Interface rules

- Every control has a name a screen reader can read, and every field a label.
- A failed action says what went wrong, in a sentence, in the form or in an error toast. Success is
  mostly visible, and a toast only says what isn't.
- Hover styles sit inside `@media (hover: hover)`.
- Every animation is off under `prefers-reduced-motion`.
- A reload keeps your place: the open form with what was typed, the settings section, the search.
- Everything is in Inter, and only code, in a block or in a line, is monospaced. `.digits` gives an address digits of one width.
- American spelling in everything the interface says.
