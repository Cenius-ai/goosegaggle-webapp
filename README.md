# GooseGaggle — complete Full-stack app command-line tool example app

Most open-source command-line tool projects ship a skeleton. **GooseGaggle** ships the whole thing: production-ready Full-stack app source, seeded demo data, and a GooseGaggle install script that runs in minutes. GooseGaggle is a single-file, standard-library-only Python CLI for a backyard flock owner to record each hen's egg tally per day, flag hens as molting or brooding (with a pause window), and print a weekly feed-convers…. Apache-2.0-licensed — [remix GooseGaggle on cenius.ai](https://cenius.ai/marketplace/p/goosegaggle?ref=gh&utm_campaign=goosegaggle-webapp) for your own branded build.


[![License: Apache 2.0](https://img.shields.io/badge/License-Apache%202.0-blue.svg)](LICENSE) ![Stack](https://img.shields.io/badge/Stack-Full--stack%20app-3b82f6) [![Built with cenius.ai](https://img.shields.io/badge/Built%20with-cenius.ai-8b5cf6)](https://cenius.ai)

[![Open in cenius.ai](https://img.shields.io/badge/▶%20Open%20%26%20edit%20in-cenius.ai-8b5cf6?style=for-the-badge)](https://cenius.ai/marketplace/p/goosegaggle?ref=gh&utm_campaign=goosegaggle-webapp)

> **▶ [Open & edit in cenius.ai](https://cenius.ai/marketplace/p/goosegaggle?ref=gh&utm_campaign=goosegaggle-webapp)** — one click to an editable workspace: describe changes in plain English, get an instant preview, one-click deploy and host. Modifications made on the platform come with full rebrand & relicense rights.

_Local clone? See [Quick start](#quick-start) below. cenius.ai is the zero-setup path._

## Demo

![GooseGaggle demo — command-line tool built with Full-stack app](.github/media/hero.gif)

▶ **[Video walkthrough](https://cenius.ai/marketplace/p/goosegaggle?ref=gh&utm_campaign=goosegaggle-webapp)** — see the app in action on the cenius.ai project page · [MP4 file](.github/media/demo.mp4)

## Screenshots

<img src=".github/media/shot-1.png" width="32%" alt="GooseGaggle command-line tool screenshot 1"/> <img src=".github/media/shot-2.png" width="32%" alt="GooseGaggle command-line tool screenshot 2"/>

## Quick start

```bash
./install.sh   # installs dependencies + seeds demo data
```

See [`INSTALL.md`](INSTALL.md) for full setup and usage instructions.

## Usage guide

Three things, in the order a keeper does them during a day: keep the roster, log
the eggs, mark a pause, and every week or so read the feed-conversion report.

Set `GOOSEGAGGLE_STATE` to try any of this without touching your real flock:

```bash
export GOOSEGAGGLE_STATE=/tmp/goosegaggle-try.json
```

### 1. Roster and daily tallies

```bash
$ python3 goosegaggle.py hens add Henrietta
Added Henrietta
$ python3 goosegaggle.py hens add Marshmallow
Added Marshmallow
$ python3 goosegaggle.py hens list
FLOCK · last 7 days 2024-03-05 → 2024-03-11
─────────────────────────────────────────────
HEN          EGGS  STATUS
Henrietta       0  ok
Marshmallow     0  ok
─────────────────────────────────────────────
2 hens · 0 eggs in the last 7 days
```

Names are unique ignoring case, so a second `hens add henrietta` exits 2 and
changes nothing. A blank name or one longer than 40 characters is rejected the
same way:

```bash
$ python3 goosegaggle.py hens add "  "
error: hen name cannot be blank
$ echo $?
2
```

Logging eggs takes one command per nest-box visit. `--eggs` defaults to `1` and
`--date` to today, and every call appends its own ledger entry, so two visits in
a day add up:

```bash
$ python3 goosegaggle.py tally Henrietta
Henrietta: 1 egg on 2024-03-11
$ python3 goosegaggle.py tally Henrietta --eggs 2
Henrietta: 2 eggs on 2024-03-11
$ python3 goosegaggle.py tally Marshmallow --eggs 3 --date 2024-03-08
Marshmallow: 3 eggs on 2024-03-08
$ python3 goosegaggle.py hens list
```

_Full guide: [`USAGE.md`](USAGE.md)_

## Features

- Hen registry and daily egg tally
- Molting and brood pause flags
- Weekly feed conversion summary

## Architecture

No external services required: the entire command-line tool runs from this Full-stack app repo (14 files). Top-level layout: `tests/`. One command (`./install.sh`) covers dependency setup and demo-data seeding. Full setup details: [`INSTALL.md`](INSTALL.md).

## FAQ

### How do I self-host GooseGaggle?

Pull the repo, run `./install.sh`, and you are up — the script installs packages and pre-seeds the database. [`INSTALL.md`](INSTALL.md) covers any platform-specific tweaks.

### Can I rebrand or white-label GooseGaggle?

Yes — and the easiest way is [remixing it on cenius.ai](https://cenius.ai/marketplace/p/goosegaggle?ref=gh&utm_campaign=goosegaggle-webapp): modifications made on the platform come with full rebrand and relicense rights over your derivative.

### What license does GooseGaggle use?

Yes — Apache-2.0-licensed, so commercial use, modification, and distribution are all permitted. Read the full terms in [LICENSE](LICENSE).

### What is GooseGaggle built with?

GooseGaggle runs on Full-stack app. This repo holds the full production source: you can inspect every part of it before deploying. Highlights include weekly feed conversion summary.

### Is GooseGaggle editable without a developer?

Non-developers can use [cenius.ai](https://cenius.ai/marketplace/p/goosegaggle?ref=gh&utm_campaign=goosegaggle-webapp) to make changes. Describe your goal in everyday language and the platform delivers an updated, ready-to-run project — zero coding on your part.

## License & rebranding

Released under the [Apache License 2.0](LICENSE) (© 2026 Cenius AI) — free for personal and commercial use. The Cenius name/logo are trademarks (see NOTICE).

**Need a customized version?** [Remix this app on cenius.ai](https://cenius.ai/marketplace/p/goosegaggle?ref=gh&utm_campaign=goosegaggle-webapp) — modifications made on the platform come with **full rebrand & relicense rights** over your derivative.

## Built with cenius.ai

This entire application — code, design, seeded demo data — was generated on **[cenius.ai](https://cenius.ai)** from a plain-English description.

- 🚀 [Build your own app on cenius.ai](https://cenius.ai)
- 🎛️ [Remix GooseGaggle on the marketplace](https://cenius.ai/marketplace/p/goosegaggle?ref=gh&utm_campaign=goosegaggle-webapp) — open it in a workspace, prompt for changes, and ship your own version.

More open-source apps: [the Cenius-ai catalog](https://github.com/Cenius-ai) · [showcase index](https://github.com/Cenius-ai/showcase)
