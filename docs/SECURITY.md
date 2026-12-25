# Security

## Reporting a problem

Report security problems privately, through GitHub's
[private vulnerability reporting](https://github.com/hyprlab/punchdown/security/advisories/new)
(Security, then "Report a vulnerability"), or by email to
hyprlab@proton.me. Please don't open a public issue.

Expect a reply within a week. A fix ships as an urgent patch release
([RELEASING.md](RELEASING.md#urgent-patches)), the reporter is credited in the
changelog unless they ask not to be, and an embargo the reporter proposes is
respected, ending when the fixed release ships. Serious issues get a GitHub
Security Advisory, and a CVE where one is warranted.

Only the latest stable release receives security fixes.

## What the app defends against

| Threat | Defense |
| --- | --- |
| Cross-site request forgery | A per-session token on every POST, PUT, PATCH and DELETE, compared in constant time |
| Cross-site scripting | Jinja autoescaping; user text rendered with `textContent` in JavaScript; Markdown and the HTML in it through an allowlist sanitizer |
| Clickjacking | `X-Frame-Options: DENY` |
| Someone at an admin's open screen | The key to the saved passwords is only given for the admin's own password, asked for again. Changing one's own password asks for it too, and wrong ones count with those at sign-in |
| Password guessing | Salted hashes (Werkzeug's scrypt/pbkdf2); a throttle of eight failures per account and address per fifteen minutes; optional Cloudflare Turnstile, turned on in Settings > Security only after a challenge passes with the new keys |
| Open redirects | The post-sign-in `next` must be a same-site path |
| Session theft | `HttpOnly` and `SameSite=Lax` cookies; `Secure` with `SESSION_COOKIE_SECURE=1`; sign-in ids carry a stamp of the password, so changing or resetting it ends every other session and remember-me cookie of the account |
| Reading the saved passwords | Usernames and passwords are encrypted (Fernet: AES-128-CBC with an HMAC) under a key that is never in the database. A password is sent only when it is asked for, one at a time, to an account that can edit, and who asked is kept for a year; pages, forms, search, drafts, the API and backups never hold one that can be read |
| API tokens | 256 random bits, of which only a hash is stored. They open the API and the MCP server and nothing else, and those two never look at the session cookie, so another site can't use a sign-in. A token never does more than its account may at that moment, and a restore ends them all |
| A hostile backup | Only an admin can add one. It is checked before it is kept and again before it is restored: nothing but what a backup has, no links, an intact database with an admin in it, not from a newer version |
| The connection to Tiles | Its token is stored encrypted, only an admin can set it, and it reads and changes services in Tiles and nothing else. Passwords are never sent |
| An account that only reads | Every route that changes something refuses it, and it never sees sign-ins |
| Files put in documents | Served only to someone signed in, from random names, with `nosniff`; anything but common image types is a download |
| Icons and photos | An icon library's drawings go through an allowlist sanitizer. Uploaded icons and logos are only shown as pictures, under a policy that runs no script. A photo is drawn anew, which leaves out what the camera wrote in it, such as where it was taken |
| Telling others what is in the library | A browser is never sent to another service for icons: the server asks for them, and keeps what it gets ([Icons and photos](DOCUMENTATION.md#icons-and-photos)) |
| A hostile import | Only an admin can import. Nothing in the archive is unpacked by its own name, the size of a database or a spreadsheet is capped, and a failure rolls everything back |
| A default password | There is none: the first account is created in the setup wizard |
| Stale pages | HTML is served `no-store` |
| Running as root | The container runs as an unprivileged user |

## Out of scope

- Changing a password doesn't revoke the account's API tokens; that is done one by one, in Settings >
  API tokens. Deleting the account does.
- Everyone who can sign in reads the whole library; there are no private records.
- Whoever can read the volume has both the database and the generated key, unless
  `SECRETS_KEY` is kept elsewhere.
- The app sends no email, so there is no self-service password reset; an
  admin resets passwords in Settings, or with `flask reset-password`.
- There is no two-factor authentication yet.
- TLS is the reverse proxy's job.
- The in-memory sign-in throttle resets when the container restarts.
- The Turnstile secret is stored in the database unencrypted, like every other
  setting; whoever can read the volume can read it. It is never sent to a
  browser.
