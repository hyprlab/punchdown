# Features

Everything Punchdown does. The [README](../README.md) has the short
version, and [DOCUMENTATION.md](DOCUMENTATION.md) covers installing and
running it.

**Contents**

- [Hardware and software](#hardware-and-software)
- [Documents](#documents)
- [Connections](#connections)
- [Search](#search)
- [Labels](#labels)
- [Importing](#importing)
- [The interface](#the-interface)
- [Accounts](#accounts)
- [API and MCP](#api-and-mcp)
- [Operations](#operations)

## Hardware and software

- 32 kinds, from servers, switches and UPSes to services, VLANs, domains, backup jobs and
  licenses, each with the fields that suit it. "Other" kinds take any fields.
- IP and MAC addresses for as many interfaces as a device has, copied with a click. Tick what each
  is (Ethernet, Wi-Fi, LAN, Management) and what each sign-in is for (Web, SSH), or type your own.
- Storage as a row for each sort of drive: how many, how large and what type, what it is
  used for and how it is set up (Boot, VMs, Mirrored, RAIDZ1) to tick, and notes.
- Little to type: nearly every field opens a list of popular choices for that kind and what you
  used before, narrowed as you type, and takes your own. An admin page, an SSH address, a
  gateway or a path is offered from the name and addresses already filled in.
- About 60,000 models to search, most from the last 20 years: servers, PCs, laptops, processors,
  graphics cards, boards, network gear, storage, power, cameras, smart home devices and more.
  Choosing a model fills in its maker, and choosing a maker narrows the models.
- A hostname that follows the name as you type it ("Robin's Rack Server" becomes
  `robins-rack-server`) until you write your own.
- An icon for each record, if the one of its kind won't do: search app logos, Material, Font Awesome
  and the rest of Iconify at once, in any color, or upload your own. The form offers the logos
  that match the name, the system or the maker ([Icons and photos](DOCUMENTATION.md#icons-and-photos)).
- A photo of the thing itself, at the top of its page.
- A featured image and a gallery of photos for each document.
- Every tag, and every piece of hardware and software a record can name, in a list to tick.
- Port maps, outlet maps and reserved addresses as rows that number themselves.
- Sign-ins, as many as needed, with the username and password stored encrypted
  ([Security](SECURITY.md)). A password is fetched only when it is shown or copied.
- Fields of your own on any record, and notes in Markdown.
- What runs on what: a server's page lists its virtual machines and services, and the
  documents about them.
- Changing a record's kind keeps everything it has.

## Documents

- Markdown with tables, footnotes, highlighted code, callouts and highlights
  ([Writing](DOCUMENTATION.md#writing)).
- A form beside the page, which shows the document as it will look while it is written.
- A toolbar and the usual keys; lists that go on by themselves; images and files pasted,
  dropped or chosen.
- Starters for the common ones, such as a how-to, a runbook or a change log. Go between them at any time: what you wrote in one is kept.
- Checkboxes ticked on the page, without opening the form.
- "On this page" for longer documents, following what is being read.
- What is typed is kept as a draft until it is saved. Two people editing the same document are
  told, and nothing is overwritten by accident.

## Connections

- A document can be connected to several pieces of hardware and software, and shows on the page of
  each. Writing a `[[link]]` to one connects it too.
- `[[Links]]` to any record or heading, suggested while typing, that follow a rename.
- New hardware and software starts with a tag for its kind, such as `server` or `access-point`.
- All tags in Settings, to rename, join, remove, or add before they are used.
- Tags in a field or in the text as `#tag`, nested as `#network/vlan`. A tag's page
  shows everything with it and the tags it goes with; renaming one changes it everywhere.
- Every page lists what links to it, and a document the others most like it.

## Search

- One field at the top of every page, with results as you type and the match marked.
- Titles, text, tags, fields, addresses, serial numbers, and the names of what a
  document is about.
- Filters beside the results, by type, kind, tag and what it is connected to, with counts. Every
  filter can be typed too ([Search](DOCUMENTATION.md#search)).
- A suggestion when a word is misspelled, and an offer to write what isn't there.

## Labels

- Asset tags given to new hardware (PD-1000, PD-1001), with your own prefix and numbering.
- 4 × 1 inch labels for hardware, with the asset tag, name, serial number, addresses, and a QR
  code that opens the page. As a PDF or printed from the browser, one or all of a list
  ([Labels](DOCUMENTATION.md#labels)).
- A "Property of" line and a logo.

## Importing

- Imports a CSV file, or cells pasted from a spreadsheet, one step at a time: the columns are matched to
  the fields here by their names and what is in them, words such as "Active" are understood or asked
  about, and you see every row before anything is saved. What is here already can be left alone,
  filled in or written over, and what was added can be undone
  ([Importing a spreadsheet](DOCUMENTATION.md#importing-a-spreadsheet)).
- Imports a Hyprvolt backup or JSON export, with documents, files, tags, connections and
  passwords, after showing what it would bring
  ([Importing from Hyprvolt](DOCUMENTATION.md#importing-from-hyprvolt)).

## Tiles

- Matches the services on a [Tiles](https://github.com/hyprlab/tiles) dashboard with the hardware and
  software here, by MAC and IP address, port, hostname, container and name. You check every match, and
  can add the services that have no record yet.
- Keeps both the same afterwards: a change in one is made in the other, or waits for you to approve or
  edit it, as you choose for each direction ([Tiles](DOCUMENTATION.md#tiles)).
- A sync button on each connected record, to see what differs, pull or push it, give that record a way of
  its own or disconnect it.

## The interface

- A dashboard to land on: each machine with the icons of everything that runs on it, what was
  changed lately, warranties, renewals and certificates that end in the next 60 days or did in the
  last 30, and the hardware nothing is written about yet, with a button to write it.
- The sidebar on the left, the page in the middle, and forms in a panel on the right whose width
  can be dragged. Only the settings and the setup guide are windows over the page.
- Rows or cards, sorting, filters, pinned records, and paging by button or by scrolling.
- Deleting is undone with one click, or from the trash for 30 days.
- A key for everything common ([Keyboard](DOCUMENTATION.md#keyboard)).
- Light and dark themes, and the whole app on a phone.

## Accounts

- A setup guide after the first sign-in, which explains how the library works while you add your first
  hardware, software and documents, or bring them from Tiles, a spreadsheet or Hyprvolt.
- Email sign-in, a first-run setup wizard, and preferences and a photo for each account. There is no
  default account or password. The first account is the admin.
- Viewers, who read and never see sign-ins, editors, and admins ([Accounts](DOCUMENTATION.md#accounts)).
- A sign-in throttle, and Cloudflare Turnstile on the sign-in and sign-up pages,
  set up from Settings ([Turnstile](DOCUMENTATION.md#turnstile)).
- Admins manage accounts and roles, open or close registration, and change instance settings live.
- A copy of the key to the saved passwords to download, once you give your password again, a way to
  put it back, and a list of who looked at which password.
- In Settings > About, an admin can check GitHub for a newer release and anyone
  can open the release notes.

## API and MCP

- Tokens for scripts and assistants, made and revoked by each account, read only if you like.
- A REST API over the whole library, which describes itself.
- An MCP server with the same as tools: an assistant can search, read, write documents and fill in
  hardware and software. Usernames and passwords are out of its reach
  ([API and MCP](DOCUMENTATION.md#api-and-mcp)).

## Operations

- A backup of everything each day, kept as long as you choose. Restore one from the list in Settings
  or from a file ([Backups](DOCUMENTATION.md#backups)).
- gunicorn, and SQLite in WAL mode in one Docker volume.
- Guarded migrations that run by themselves at startup.
- A background worker for periodic work, which can be turned off.
- `/healthz`, used by the image's `HEALTHCHECK`
  ([Health](DOCUMENTATION.md#health)).
- `flask` commands for users and backups
  ([Commands](DOCUMENTATION.md#commands)).
- Settings for running behind a reverse proxy
  ([Behind a reverse proxy](DOCUMENTATION.md#behind-a-reverse-proxy)).
