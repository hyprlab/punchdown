<p align="center">
  <img src="data/repo/logo.png" width="72" alt="Punchdown logo">
</p>

<h1 align="center">Punchdown</h1>

<p align="center"><strong>Document your stuff!</strong></p>

<p align="center">
  <a href="docs/FEATURES.md">Features</a> ·
  <a href="docs/DOCUMENTATION.md">Documentation</a> ·
  <a href="https://github.com/hyprlab/punchdown/releases">Releases</a> ·
  <a href="https://hub.docker.com/r/hyprlab/punchdown">Docker Hub</a>
  <br>
  <a href="LICENSE"><img src="https://img.shields.io/badge/license-AGPL--3.0-blue" alt="AGPL-3.0 license"></a>
</p>

Punchdown is a self-hosted web app for documenting a homelab or a small network.
Every server, switch, service and VLAN gets a page, and the documents about it are
attached to it. It runs in one Docker container with its data in one SQLite volume.

![The dashboard: what runs on each server, what is due, and what was changed lately](data/repo/screenshot-dashboard.png)

## Features

- Pages for hardware and software, with fields for each of 32 kinds: addresses,
  serial numbers, specs, warranties, and sign-ins that are stored encrypted
- Documents in Markdown, with a live preview, checklists, callouts, tables,
  highlighted code and pasted images
- Connections: a document can be about several things, `[[links]]` and `#tags`
  work anywhere in the text, and each page lists what links to it
- Search as you type through everything, with filters such as `tag:backup on:pve1`
- 4 × 1 inch labels with a QR code that opens the page of what it is stuck to
- Importers for spreadsheets (CSV) and Hyprvolt libraries
- A connection to [Tiles](https://github.com/hyprlab/tiles) that matches its services with your
  records and keeps both up to date
- Viewers, editors and admins
- Automatic backups, restored from the app
- A REST API and an MCP server, for scripts and assistants, with tokens that can be read only
- Light and dark themes, and the same app on a phone

The full list is in [docs/FEATURES.md](docs/FEATURES.md).

## Screenshots

The documents, with what each is connected to and its tags:

![The list of documents, each with the hardware and software it is about](data/repo/screenshot-documents.png)

Adding hardware starts from a list of kinds, and each has its own form:

![The panel for adding hardware or software, with the kinds to choose from](data/repo/screenshot-add-hardware.png)

The page of a server has its documents, what runs on it, its addresses and its sign-ins:

![The page of a server](data/repo/screenshot-server.png)

Writing a document, with its preview beside it:

![The editor of a document next to its preview](data/repo/screenshot-writing.png)

## Install with Docker Compose

```sh
curl -O https://raw.githubusercontent.com/hyprlab/punchdown/main/docker-compose.yml
docker compose up -d
```

Then open http://localhost:8114. The first visit opens the setup wizard. The image is for
64-bit Intel, AMD and ARM machines, such as a Raspberry Pi 4 or 5 with a 64-bit system.
Configuration is covered in [docs/DOCUMENTATION.md](docs/DOCUMENTATION.md).

## Documentation

| | |
| --- | --- |
| [Documentation](docs/DOCUMENTATION.md) | Configuration, backups, the API and MCP, search, Markdown, importing |
| [Architecture](docs/ARCHITECTURE.md) | How the pieces fit, and why |
| [Contributing](docs/CONTRIBUTING.md) | Commits, prose style, tests |
| [Releasing](docs/RELEASING.md) | Versions, the beta and stable channels |
| [Changelog](CHANGELOG.md) | What changed in each release |

## AI notice

Punchdown is built by a human maintainer who uses generative AI as a development
tool. The maintainer decides what gets built, reviews the results, tests every
release and signs off on everything that ships. Commits are made under the
maintainer's name; the tool is declared here once, for the whole repository,
instead of in a trailer on every commit. The app itself contains no AI and
makes no requests to AI services.

## License

Punchdown is free software, licensed under the **GNU Affero General Public License
v3.0 or later** ([AGPL-3.0-or-later](LICENSE)).

© 2026 Hyprlab
