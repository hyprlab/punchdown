# Documentation

Installing, configuring and running Punchdown.

## Installing

Punchdown runs as one Docker container with its data in one volume.

```sh
mkdir punchdown && cd punchdown
curl -O https://raw.githubusercontent.com/hyprlab/punchdown/main/docker-compose.yml
docker compose up -d
```

Open `http://<host>:8114`. The first visit opens the setup wizard, which
creates the admin account. There is no default account or password.
Changing a password, in Settings > Account or by an admin's reset, signs the
account out everywhere else; the session that changed it stays signed in.

The wizard leads on to the setup guide, a window with its steps down the side, which fills the library with you: it shows how hardware,
software and documents go together, brings in what you have from [Tiles](#tiles),
[a spreadsheet](#importing-a-spreadsheet) or [Hyprvolt](#importing-from-hyprvolt), and has the forms to
add the rest. Its Import step comes back after each file and after Tiles, for whatever else there is to bring. Leave it at any step: it waits in the admin's sidebar until it is finished or skipped, and
**Settings > About > Setup guide** opens it again for anyone who can edit.

From a clone of the repository, `docker compose up -d --build` builds the
image from source instead: `docker-compose.override.yml` is picked up
automatically.

## Configuration

Everything is optional. Put values in a `.env` file next to
`docker-compose.yml` (`.env.example` lists them all), then
`docker compose up -d` to apply.

| Variable | Default | What it does |
| --- | --- | --- |
| `IMAGE_TAG` | `latest` | The image to run: `latest` for stable, `beta`, or a version to pin |
| `APP_NAME` | `Punchdown` | What the app calls itself |
| `APP_TAGLINE` | `Document your stuff!` | The line under the name on the sign-in page |
| `SECRET_KEY` | generated | Signs sessions. If unset, one is generated and kept in the volume. The sign-in cookies are named after it so that other apps at the same address don't sign this one out |
| `SECRETS_KEY` | generated | Encrypts the saved usernames and passwords. A Fernet key: 32 bytes in URL-safe base64, 44 characters. If unset, one is generated and kept in the volume as `secrets.key`; see [Backups](#backups) |
| `SESSION_COOKIE_SECURE` | `0` | Set to `1` when the app is served over HTTPS |
| `TRUST_PROXY` | `0` | How many reverse proxies are in front; see below |
| `TURNSTILE_SITE_KEY`, `TURNSTILE_SECRET_KEY` | empty | Cloudflare Turnstile keys; see [Turnstile](#turnstile). Usually set in the app instead |
| `MAX_UPLOAD_MB` | `25` | The largest file or photo that can be uploaded, in megabytes |
| `ALLOW_REGISTRATION` | `0` | Whether anyone can create an account |
| `WORKER_MINUTES` | `15` | How often background work runs; `0` turns it off |
| `ITEMS_PER_PAGE` | `40` | Records per page |
| `BACKUP_DIR` | `backups` in `DATA_DIR` | Where Settings > Backups keeps them; see [Backups](#backups) |
| `DATA_DIR` | `/data` | Where the database lives inside the container |

`ALLOW_REGISTRATION`, `WORKER_MINUTES`, `ITEMS_PER_PAGE` and the Turnstile
keys are only defaults for a fresh install. Once they are changed in Settings
(under General, Users or Security), what is saved there wins.

## Accounts

Everyone who signs in sees the whole library. What else an account can do is its role, which an
admin gives it in Settings > Users:

| | Viewer | Editor | Admin |
| --- | :-: | :-: | :-: |
| Read and search the library | ✓ | ✓ | ✓ |
| Print labels | ✓ | ✓ | ✓ |
| Make API tokens with their own role | ✓ | ✓ | ✓ |
| Add, change and delete records | | ✓ | ✓ |
| See saved usernames and passwords | | ✓ | ✓ |
| Manage tags | | ✓ | ✓ |
| Approve changes between Tiles and Punchdown | | ✓ | ✓ |
| Import from Hyprvolt or a spreadsheet | | | ✓ |
| Connect to Tiles and match its services | | | ✓ |
| Set up asset tags and labels | | | ✓ |
| Manage users and their roles | | | ✓ |
| Back up and restore | | | ✓ |
| Download and import the encryption key | | | ✓ |
| Change instance and security settings | | | ✓ |

Anyone can add a photo of themselves in Settings > Account: click the square beside the name, or drop an
image on it.

When anyone may sign up, they start as viewers, or as editors if you choose so there. An admin's
own role can only be changed by another admin.

## Turnstile

[Cloudflare Turnstile](https://www.cloudflare.com/products/turnstile/) puts a
challenge on the sign-in and sign-up pages, which stops most automated
password guessing and sign-up spam. It is off until an admin turns it on.

1. In the [Cloudflare dashboard](https://dash.cloudflare.com/?to=/:account/turnstile),
   add a widget and list the hostname the app is reached on (for example
   `app.example.com`, or the server's address on a LAN).
2. In the app, open Settings > Security, paste the site key and the secret key,
   and press **Verify and turn on**.
3. Complete the challenge that appears. The keys are saved only if Cloudflare
   accepts the answer, which proves they belong together and work on this
   hostname, so a wrong key can't lock anyone out.

To change keys, do the same again; leave the secret empty to keep the saved
one. **Turn off** removes the challenge at once and keeps the keys. The secret
is stored in the database and never sent to the browser.

If sign-in becomes impossible anyway (the widget's hostname list was changed,
or Cloudflare is unreachable), turn it off from the server:

```sh
docker exec punchdown flask turnstile off
```

The `TURNSTILE_*` variables still work, as a fresh-install default: with both
set and nothing saved in the app, Turnstile is on with those keys. Turning it
off in Settings overrides them.

For testing, Cloudflare publishes
[dummy keys](https://developers.cloudflare.com/turnstile/troubleshooting/testing/)
that always pass: site key `1x00000000000000000000AA`, secret
`1x0000000000000000000000000000000AA`.

## Channels

`IMAGE_TAG=beta` follows the beta channel: previews of the next minor
release, published whenever the maintainer asks. Betas can break things;
back up first. `IMAGE_TAG=1.4.0` pins a version. Switching back from beta to
`latest` works as long as the beta did not run a migration the stable can't
read, which the changelog says.

## Behind a reverse proxy

Behind Cloudflare Tunnel, Caddy, Traefik or nginx, set `TRUST_PROXY` to the
number of proxies in front, usually `1`. The app then takes the client's
address and the scheme from the `X-Forwarded-*` headers, which the sign-in
throttle and redirects need. Setting it higher than the real number lets a
client forge its address. With HTTPS at the proxy, also set
`SESSION_COOKIE_SECURE=1`.

## Updating

```sh
docker compose pull && docker compose up -d
```

In Settings > About, an admin can check GitHub for a newer release and anyone
can open the release notes. A beta is compared with betas and stable releases,
a stable version with stable ones only. The app never checks by itself.

Migrations run by themselves at startup. A MAJOR version (`2.0.0`) means an
existing install needs something done by hand; the changelog says what.

## Backups

Settings > Backups makes a backup every day and keeps the last seven; both can be changed there. A
backup is one `.tar.gz` with the library, the files put in it, the accounts and the settings. An
admin can also make one by hand and download it.

To restore, press **Restore** beside a backup in the list, or **Restore from a file** for one you
downloaded. The file is checked first, and you are asked before anything changes.

Restoring replaces everything with what the backup has. What was there is backed up first, so you
can go back to it. API tokens are not restored, so one that was revoked doesn't work again. To move to another
server, set Punchdown up there and choose **Restore from a file** under Backups.

Two things to see to yourself:

- **Another disk.** Backups are in the volume next to the data, so they are lost with it. Mount a
  folder from somewhere else and name it in `BACKUP_DIR`, or download one now and then. The app runs
  as uid 1000 and has to be able to write there.
- **The key.** A backup leaves out the key to the saved passwords, so one that goes astray gives none
  away. Download the key in Settings > Encryption, which asks for your password again, and keep it
  apart from the backups. After a restore on another server, put it back in the same place.

### By hand

Everything is in the volume, and a complete copy has three parts:

| What | Where |
| --- | --- |
| The library | `punchdown.db` |
| The key to the saved passwords | `secrets.key`, unless `SECRETS_KEY` is set |
| Files put in documents, and photos | `uploads/` |

```sh
docker exec punchdown flask backup /data/backup-$(date +%F).db
docker cp punchdown:/data/backup-$(date +%F).db .
docker cp punchdown:/data/secrets.key .
docker cp punchdown:/data/uploads .
```

Without the key the usernames and passwords in the database can't be read by anyone,
you included. Keep it apart from the database: whoever has both has the passwords.

`flask backup` uses SQLite's online backup API; copying the `.db` file by hand
while the app writes can produce a torn copy. To restore, stop the container,
replace `punchdown.db` in the volume (and remove any `-wal` and `-shm` files
beside it), and start it again.

## Commands

Run inside the container:

| Command | What it does |
| --- | --- |
| `flask create-user EMAIL [--role ROLE] [--name NAME]` | Create an account, an editor unless `--role` says `viewer` or `admin`; asks for the password |
| `flask reset-password EMAIL` | Set a new password; the way back in for a locked-out admin |
| `flask backup PATH` | Write a consistent copy of the database |
| `flask reindex` | Write the search index again, should search ever miss something |
| `flask turnstile status`, `flask turnstile off` | Show whether Turnstile is on; turn it off when nobody can sign in |

```sh
docker exec -it punchdown flask reset-password you@example.com
```

## Health

`GET /healthz` answers `{"ok": true, "version": "..."}` once the app can reach
its database, without signing in. The image's `HEALTHCHECK` uses it, so
`docker ps` shows the container as healthy or not.

## Search

Type in the field at the top of any page, or press Ctrl K. It looks through
titles, text, fields, addresses and serial numbers, and the start of a word is enough. A
document is also found by the name of what it is about. The filters beside the results only add to what is typed,
so any search can be written by hand or kept as a bookmark.

| Type | To find |
| --- | --- |
| `proxmox backup` | Both words |
| `"zfs send"` | Those words together |
| `-draft` | Without a word |
| `tag:backup` or `#backup` | With a tag, or one inside it (`backup/offsite`) |
| `on:pve1` | Connected to one piece of hardware or software |
| `kind:server` | One kind of thing |
| `type:document`, `type:hardware`, `type:software` | One type of record |
| `title:restore` | In the title only |
| `edited:7d` | Changed in the last 7 days |
| `is:pinned`, `is:untagged`, `is:loose` | Pinned, without a tag, attached to nothing |

A minus in front turns a filter around: `-tag:draft`.

## Writing

Documents and notes are Markdown: headings, lists, tables, footnotes, fenced code with
highlighting. The help button in the editor shows all of it with examples. This app adds:

| Type | To get |
| --- | --- |
| `[[pve1]]` | A link to the record of that name. It follows when the record is renamed. Hardware or software linked while you write is added to "Connected to", and leaves it with the link |
| `[[pve1#Disks\|its disks]]` | A link to a heading, in words of your own |
| `#backup`, `#network/vlan` | A tag, or one inside another |
| `- [ ] Order the disk` | A checkbox that can be ticked on the page |
| `> [!WARNING]` | A callout: `NOTE`, `TIP`, `IMPORTANT`, `WARNING` or `DANGER` |
| `==marked==` | Highlighted text |

A link to something that isn't written yet offers to write it. Images and other
files can be pasted, dropped or chosen; they are only served to someone signed in.

A table is drawn as one while you write. The buttons at a row and a column add, move, align and
delete them, and the + at its edges adds one more. Cells copied from a spreadsheet can be pasted,
into a table or as a new one. The button at the corner of a table shows it in Markdown, and back.

What is typed is kept in the browser until it is saved, so closing the panel or the
page loses nothing. Passwords are left out of that.

## Tags

A tag is made by using it. Settings > Tags has all of them: change a name where it stands, and it
changes everywhere, in the text of documents too. The name of another tag joins the two, after
asking. A tag added there can be picked in every form before anything has it.

## Models and hostnames

Type a few letters or numbers of a model, processor or graphics card, in any order ("r730", "ryzen
7950"), and press Enter for the best match. If yours isn't found, type its name and choose Add; it
is on the list from then on. The lists come with Punchdown, so nothing is asked of the internet.

The hostname follows the name while you type: lower case, a hyphen for each space, nothing but
letters, digits and hyphens. Write one of your own, with a domain if you like, and it stays.

## Asset tags

New hardware is numbered as it is saved: PD-1000, PD-1001 and on. Type a tag of your own in the form
to use that instead. In Settings > Asset tags an admin sets the prefix, the next number and how many
digits it has at least. A number already in use is skipped, one is never given twice, and tags
already given stay as they are when the numbering changes. Hardware brought over from Hyprvolt keeps
its tag, and what has none gets one.

## Icons and photos

Everything has the icon of its kind until you choose another: Edit, then Choose under Icon.
"Everywhere" searches all of these at once, and each has a place of its own:

- App logos, some thousands of apps and brands, from Dashboard Icons
- Material, Font Awesome, and everything else on Iconify, in the text's color or one you pick
- Your uploads: SVG, PNG, JPEG or WebP, up to 2 MB each

The form also offers logos that match the name, the system or the maker. The icon you choose is
copied into the database, so it is there without the internet and in every backup.

To find icons, the server asks `api.iconify.design` and `cdn.jsdelivr.net`, and keeps the answers
in `icon-cache/` in the volume. Your browser never contacts them. They see your server's address
and which icons are looked for: the words you search for, and the logos that match a form's name.
Without a way out, uploads and the icons already chosen still work.

A photo is a JPEG, PNG or WebP up to `MAX_UPLOAD_MB`. It is turned upright, made to fit 2000 pixels,
and kept without what the camera wrote in it, such as the place.

A document has a featured image, shown at the top of its page and on its card, and a gallery of any
number of photos under its text. Choose or drop several at once, then drag them into order or use the
arrow keys.

A photo or an image in a text opens over the window when it is clicked, with the others before and after it. The
wheel, a pinch, a click or `+` and `-` go closer, dragging moves it, and `0` shows all of it again.

## Labels

The label button over the hardware list prints a label for each thing in it, and the one on a
page prints that one. A label is 4 × 1 inch and has the asset tag or the name,
the serial number, the first IP and MAC address, and a QR code that opens its page. Print the PDF at
actual size. An admin can add a "Property of" line and a logo in Settings > Asset tags.

The code holds the address the app was opened at when the label was made. Open it by the
address other devices use, not `localhost`, before printing.

## Importing a spreadsheet

An admin can make records of a CSV file in Settings > Import: hardware, software or documents, one a
row. Every spreadsheet and most inventory apps save one, and cells copied from a spreadsheet can be
pasted instead. Any columns do, in any order, with commas, semicolons or tabs between them, up to
2,000 rows and 10 MB.

1. **File.** Choose it, or paste the cells.
2. **Columns.** Each is matched to a field by its name and what is in it. Change what is wrong. A column
   no field fits is kept as a field of its own, or left out. A column can say what each row is
   (`Server`, `VM`), or you choose one kind for all of them.
3. **Values.** Only when there are words a list here doesn't have, such as a status of your own: say
   what each means.
4. **Check.** What would be added, row by row, and what to look at. Nothing is saved yet.
5. **Done.** With an undo, which moves what was added to the trash.

Values are written the way the app keeps them: `65536` under `Memory (MB)` becomes 64 GB, dates can be in
any usual form, and `active` is "In use". What doesn't fit its field is kept as a field of the
record's own, and listed under **Check**. Passwords are encrypted, and are not shown at any step.

| Column | Becomes |
| --- | --- |
| Several of IP or MAC addresses, or several in one cell | An interface each, named after the column |
| Runs on, Host | A connection to the hardware or software of that name, in the file or here already |
| Tags | Tags, divided by commas |
| Connected to, for a document | Connections to the hardware and software of those names |

A row with the kind and name of something here already is left out, unless you choose under **Check** to
fill in what is missing, write over it or add it again. An empty cell never empties a field.

## Importing from Hyprvolt

An admin can bring a Hyprvolt library over in Settings > Import or in the setup guide.
It takes either file Hyprvolt writes:

| File | From, in Hyprvolt | Brings |
| --- | --- | --- |
| A backup (`.tar.gz`) | Settings > Backups | Everything, attached files included |
| The JSON export | Settings > Admin | Everything but files and passwords |

To bring the passwords, use a backup and give Hyprvolt's secrets key with it:
Settings > Secrets there downloads it. The key is used for that import only, and the passwords
are encrypted again with this app's own key.

**Next** shows what would be made and what would be left out, without saving
anything. **Import** then saves it. Importing the same library again adds only
what is new; what was edited here in the meantime stays as it is. With more than one Hyprvolt, import
each in turn.

Some things take another form here, as this app has only hardware, software and documents:

- Racks, rooms and sites become the location field of what is in them.
- IP addresses, ports, cables, installed software and DNS records go to the page of the
  device, service or domain they belong to.
- People, vendors, contracts, maintenance and changes become documents with a tag.
- Restricted documents are left out unless you ask for them: here, everyone who signs in can read them.

## Tiles

[Tiles](https://github.com/hyprlab/tiles) is a dashboard for the services of a homelab. An admin can
connect it, so that a service there and its page here are kept the same:

1. In Tiles 2.23.0 or later, make a connection link in Settings > Punchdown.
2. Here, open Settings > Tiles, choose **Connect to Tiles** and paste it. If the link says `localhost`,
   put the server's IP address there instead.
3. Check each match. Services are matched by MAC address, IP address and port, hostname, container
   and name, and each says why; those under **Weak matches** are less certain. Nothing is connected until you have looked at it, and any match can
   be changed to another record, from a list you can search.
4. The rest are skipped. Tick those to add here, or all of them at once, and say what each one is.
5. Choose what happens when something changes later, and look over what would be done. Nothing is
   saved before **Connect them**.

Only this app has to reach Tiles; Tiles never calls here. Changes are looked for every 30 seconds, and
at once after a save here. `WORKER_MINUTES=0` turns that off too.

| Kept the same | Notes |
| --- | --- |
| Name, address, IP address | |
| What it is for | The description in Tiles |
| Icon | One you uploaded stays in the app it is in |
| MAC address, container | Only from Tiles to here |

Each direction can change the other app by itself, ask first or do nothing. To begin with, a change in
Tiles is made here and a change here waits. What waits is on the **Tiles** page in the sidebar, where
an editor can use either value, write another or leave both as they are. Some things always wait there:

- A value changed in both apps since they last agreed, or emptied in one.
- A service that is new in Tiles, or no longer there.
- A record matched with a service that is moved to the trash here. New records here are never added to Tiles.

A record that is connected has a sync button at the top of its page, with a dot when something of it
waits. It opens what differs from Tiles right now, and there an editor can:

- Sync it at once, or pull from Tiles or push to it, a single field or everything that differs. Pulling
  or pushing everything never empties a field.
- Choose how this record is kept in sync, whatever is set for the rest: both ways, one way, asking first,
  or only by hand.
- Disconnect it from Tiles. Both keep what they have.

**Disconnect** in Settings > Tiles ends it for all. Both apps keep what they have.

## API and MCP

A script or an assistant can use the library with a token from Settings > API tokens. A token acts
as the account that made it, with that account's role, and can be limited to reading. It is shown
once, works until it is revoked, and never gives or takes a username or password.

```sh
curl -H "Authorization: Bearer pd_..." http://localhost:8114/api/v1
```

That address lists everything the API can do, with the arguments each call takes. A `GET` or
`DELETE` takes them in the address, the others as a JSON object. An error is `{"error": "..."}`,
in words.

| Call | Does |
| --- | --- |
| `GET /me` | Say whose token it is |
| `GET /search?query=...` | [Search](#search), with the same filters |
| `GET /kinds`, `GET /kinds/{kind}` | List the kinds, and the fields one has |
| `GET /assets`, `POST /assets` | List or add hardware and software |
| `GET`, `PATCH`, `DELETE /assets/{id}` | Read, change or delete one |
| `POST /assets/{id}/restore` | Bring one back from the trash |
| The same under `/documents` | For documents |
| `GET /tags`, `POST /tags/rename`, `POST /tags/remove` | List, rename or remove tags |

`PATCH` changes only what you send. Send the `version` you read with it, and it is refused if
someone saved in between.

The MCP server is at `/mcp` and offers the same as tools. Assistants that connect to a server over
HTTP take something like this in their settings, which Settings > API tokens fills in for you:

```json
{
  "mcpServers": {
    "punchdown": {
      "type": "http",
      "url": "http://localhost:8114/mcp",
      "headers": { "Authorization": "Bearer pd_..." }
    }
  }
}
```

What an assistant reads goes to whoever runs it. Give it a token that only reads unless it should
write.

## Keyboard

| Key | Where | What it does |
| --- | --- | --- |
| Ctrl K, ⌘K or `/` | anywhere | Search |
| ↓, ↑, Enter | the search field | Choose a result, open it |
| `n` | anywhere | New document |
| `a` | anywhere | Add hardware or software |
| `e`, `p` | a page | Edit, pin to the sidebar |
| Ctrl S, Ctrl Enter | a form | Save |
| Ctrl B, Ctrl I, Ctrl E | the editor | Bold, italic, code |
| Tab, Shift Tab | a list in the editor | Indent, and back |
| Tab, Enter | a table in the editor | The next cell, the one below; after the last a new row |
| Shift Enter | a table in the editor | A new line in the cell |
| Esc | a form, a search, a dialog | Close it |

## Troubleshooting

**Settings > Tiles says "Not working".** The reason is beside it. If Tiles moved, or its link was
removed there, make a new link in Tiles and connect again: the matches are kept.

**"Your session expired. Reload the page and try again."** The CSRF token no
longer matches, usually because the secret key changed (a new `SECRET_KEY`, or
a lost volume) or the session cookie was cleared. Reload.

**Signed out on every restart.** `SECRET_KEY` is unset and the volume is not
persistent, so a new key is generated each time. Keep the volume, or set
`SECRET_KEY`.

**"Too many attempts."** Eight failed sign-ins for one account from one
address lock that pair out for fifteen minutes. Restarting the container
clears it. Behind a proxy without `TRUST_PROXY`, every client shares the
proxy's address.

**"This can't be read with the key in use."** `secrets.key` was replaced or
lost, or `SECRETS_KEY` changed. Import the old key in Settings > Encryption, or type the
passwords again.

**The challenge on the sign-in page fails for everyone.** The Turnstile
widget no longer lists the hostname the app is reached on. Run
`docker exec punchdown flask turnstile off`, fix the hostname list in the
Cloudflare dashboard, then turn it back on in Settings > Security.

**The container stays unhealthy.** `docker compose logs` shows why. The usual
cause is a volume the container user (uid 1000) can't write to.
