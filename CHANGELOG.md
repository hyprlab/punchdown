# Changelog

All notable changes to Punchdown are documented here. The format follows
[Keep a Changelog](https://keepachangelog.com/en/1.1.0/), and the project uses
[Semantic Versioning](https://semver.org/).

## Unreleased

## [1.1.0] — 2026-12-29

### Changed
- The panel stays open, with what is typed in it, as you go from page to page
- The panel is beside the page in every window wide enough for both. It lies over the page only on a phone

## [1.0.5] — 2026-12-29

### Changed
- Sign out asks first, just above your name in the sidebar

## [1.0.4] — 2026-12-28

### Changed
- In the setup guide, importing from Hyprvolt or a spreadsheet and connecting to Tiles lead back to the Import step, for another file or source
- The groups of matches with Tiles are called Matches, Weak matches and Unmatched, in that order

## [1.0.3] — 2026-12-28

### Changed
- Importing from Hyprvolt goes step by step, as a spreadsheet does

### Fixed
- Importing from Hyprvolt in the setup guide stays in the guide and leads on to its next step

## [1.0.2] — 2026-12-26

### Fixed
- Settings > Import says where Hyprvolt keeps its secrets key: Settings > Secrets, not Settings > Security

## [1.0.1] — 2026-12-26

### Security
- Updated Pillow, requests and Flask in the image to versions that fix known vulnerabilities, most of them in reading images

## [1.0.0] — 2026-12-26

### Added
- A setup guide that shows how the library works while you add your first hardware, software and documents, or bring them from Tiles, a spreadsheet or Hyprvolt
- A dashboard with what runs where, what changed lately, the renewals and warranties that are near, and what has no document yet
- Pages for hardware and software, with fields for each of 32 kinds, IP and MAC addresses, and sign-ins stored encrypted
- Asset tags given to new hardware, PD-1000 and up, with a prefix and numbering of your own in Settings
- Storage as a row for each sort of drive, with what it is used for to tick and notes
- Lists to pick from in nearly every field of the forms: popular choices, what is already in the library, every tag and record, and addresses made from the name and IP, each with room for your own
- Lists of about 60,000 models of hardware, processors, graphics cards and systems from the last 20 years, searched as you type; a model chosen fills in who makes it
- A hostname beside the name that follows it as you type, in lower case with hyphens
- A tag for its kind on everything new, such as `server`, to keep or take off
- An icon of your own on hardware and software, from the logos of thousands of apps, Material, Font Awesome, all of Iconify or an upload, with the logos that match a name offered in the form
- A photo of each piece of hardware or software
- A featured image for each document, at the top of its page and on its card, and a gallery of photos under its text
- Photos and the images in a text open over the window to look at closely: the wheel, a pinch or a click goes closer, and the others come before and after
- Port maps, outlet maps and reserved addresses as numbered rows
- Documents in Markdown with a live preview, starters, checklists, pasted images and drafts, each attached to any number of pieces of hardware and software
- Starters for a new document to go between at any time, each keeping what you wrote in it
- Tables drawn as tables in the editor of documents and notes, with a menu to add, move, align and delete rows and columns, the keys of a spreadsheet, and cells pasted from one
- `[[Links]]` and nested `#tags` in any text, with suggestions while typing, and on every page a list of what links to it
- Hardware and software linked in a document's text is connected to the document by itself
- Search on every screen, with results while typing and filters by type, kind, tag and what a document is about
- Lists of documents with columns for what each is connected to and its tags, and a `+3` that opens all of them where they don't fit
- 4 × 1 inch labels with a QR code, as a PDF or printed from the browser
- Importing a CSV file or cells pasted from a spreadsheet, with its columns matched to the fields, a check of every row first, and an undo
- Importing a Hyprvolt backup or export, with a check first of what it would bring
- A connection to Tiles: its services matched with the hardware and software here or added, every match checked by you, and changes in either app made in the other or held for you to approve
- A sync button on each record that is connected to Tiles, to see what differs, pull or push it, choose how that record is kept in sync or disconnect it
- A trash that keeps deleted records for 30 days
- Viewers, who never see sign-ins, editors and admins, with a choice of what new sign-ups start as
- A photo for each account, beside its name in the sidebar and in the list of users
- All tags in Settings, to add, rename, join and remove
- Automatic backups with the files and accounts in them, to download in Settings and restore from the list or a file
- A copy of the passwords' encryption key to download, after giving your password again, and to import, and a list of who looked at which password
- API tokens, a REST API and an MCP server, for scripts and assistants to search, read and write the library

## [0.1.0] — 2026-12-24

### Added
- The first version, started from the Hyprlab Flask template
