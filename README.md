# AI Based Email Marketing

A multi-business B2B outreach control center — find leads, enrich them with AI,
draft personalized emails, run campaigns, and track every send from one calm,
keyboard-friendly dashboard. Built with Flask, htmx, Alpine.js and Tailwind, and
backed by plain CSV files so there's no database to babysit.

> Think of it as a tiny outbound agency that lives on your laptop. You bring the
> prospects; it brings the enrichment, the copywriting, and the paper trail.

![Dashboard](docs/media/dashboard.png)

---

## Table of contents

- [What it does](#what-it-does)
- [Screenshots](#screenshots)
- [Tech stack](#tech-stack)
- [Get it running (beginner-friendly)](#get-it-running-beginner-friendly)
- [Configuration](#configuration)
- [Project layout](#project-layout)
- [How the data works](#how-the-data-works)
- [Testing](#testing)
- [Live demo](#live-demo)

---

## What it does

- **Multi-business workspaces** — run outreach for several brands from one app and
  switch between them with the business picker in the sidebar. Each business keeps
  its own sender identity, tone, and settings.
- **Lead management** — add leads by hand, import them, or fetch fresh prospects
  through Apify. Every lead gets a health score, tags, and an enrichment status.
- **AI enrichment** — pull a lead's LinkedIn profile and website, then let Claude
  summarize who they are and why they'd care, so you write to a person and not a row.
- **Campaigns** — group leads into sequenced campaigns with steps, delays, and
  per-step templates. Watch drafted / approved / sent counts move in real time.
- **Templates + block library** — reusable HTML/MJML email templates with
  `{{first_name}}`-style variables and AI-assisted section writing.
- **Drafts → Outbox pipeline** — nothing sends without review. Drafts get an AI
  review score; approved mail moves to the Outbox and out through Brevo.
- **Tools** — a built-in AI chat, a Jina web reader, and a LinkedIn profile
  scraper, all wired into the same enrichment brain.
- **Command palette + toasts** — `Cmd/Ctrl+K` search, instant htmx updates, and
  friendly toast notifications throughout.
- **Fully responsive** — the sidebar collapses into a slide-over menu on phones,
  so you can triage your outbox from the couch.

## Screenshots

| Leads | Campaigns |
| --- | --- |
| ![Leads](docs/media/leads.png) | ![Campaigns](docs/media/campaigns.png) |

| Templates | Drafts |
| --- | --- |
| ![Templates](docs/media/templates.png) | ![Drafts](docs/media/drafts.png) |

| Outbox | Settings |
| --- | --- |
| ![Outbox](docs/media/outbox.png) | ![Settings](docs/media/settings.png) |

| AI Tools | On mobile |
| --- | --- |
| ![AI Chat](docs/media/tools-chat.png) | ![Mobile menu](docs/media/mobile-menu.png) |

## Tech stack

- **Backend:** Python 3.10+ and [Flask](https://flask.palletsprojects.com/) 3
- **Frontend:** server-rendered Jinja templates + [htmx](https://htmx.org/),
  [Alpine.js](https://alpinejs.dev/), and [Tailwind CSS](https://tailwindcss.com/)
  (all via CDN — no build step)
- **Storage:** flat CSV files through a thread-safe `CSVStore` (no database required)
- **Integrations:** Claude (via the Kiro proxy), Brevo (email), Apify (leads),
  Jina (web reader) — every one is optional and degrades gracefully if a key is missing

## Get it running (beginner-friendly)

You'll need **Python 3.10 or newer** and **git**. That's it — no Node, no database.

Check your Python version first:

```bash
python3 --version   # should print 3.10.x or higher
```

**1. Clone the repo**

```bash
git clone https://github.com/waleedsworld/moveFiles.git
cd moveFiles
```

**2. Create a virtual environment** (keeps dependencies tidy and out of your system Python)

```bash
python3 -m venv venv
source venv/bin/activate        # Windows: venv\Scripts\activate
```

**3. Install the dependencies**

```bash
pip install -r requirements.txt
```

**4. Set up your environment file**

```bash
cp .env.example .env
```

Open `.env` and drop in any API keys you have. Don't have any yet? No problem —
leave them blank and turn on **Mock email** in Settings to explore everything
without sending real mail or spending a cent.

**5. Fire it up**

```bash
python app.py
```

You'll see:

```
============================================================
  AI Based Email Marketing — Control Center
  Running on http://localhost:5005
============================================================
```

Open **http://localhost:5005** in your browser, create your first business, and
you're off. The data files create themselves on first write — no migrations, no seeds.

> Prefer a different port? `PORT=8080 python app.py`. Want the reloader off?
> `FLASK_DEBUG=0 python app.py`.

## Configuration

Everything is driven by environment variables (see `.env.example`):

| Variable | What it's for | Required? |
| --- | --- | --- |
| `FLASK_SECRET_KEY` | Signs session cookies | Recommended |
| `PORT` | Port to serve on (default `5005`) | No |
| `FLASK_DEBUG` | `1` for the auto-reloader, `0` for quiet | No |
| `KIRO_API_KEY` | Claude access for AI features | Optional |
| `BREVO_API_KEY` | Sends real transactional email | Optional |
| `APIFY_API_KEY` | Lead sourcing + LinkedIn enrichment | Optional |

Leave any of the integration keys blank and the app simply hides or mocks that
feature instead of crashing. Progress over perfection.

## Project layout

```
moveFiles/
├── app.py               # Flask routes + view logic (the front desk)
├── main.py              # Apify lead-finder CLI
├── linkedin_scraper.py  # Standalone LinkedIn profile scraper
├── jina_reader.py       # Jina web-reader helper
├── kiro_chat.py         # Claude-via-Kiro chat client
├── services/            # The brains: one service per domain
│   ├── lead_service.py       campaign_service.py   template_service.py
│   ├── email_service.py      business_service.py   ai_service.py
│   ├── block_service.py      jina_service.py       linkedin_service.py
│   ├── event_service.py      csv_store.py          schemas.py
│   ├── ab_service.py         # A/B experiment assignment + event hook
├── templates/           # Jinja pages, components, and partials
├── data/                # CSV "database" (auto-created, git-ignored)
└── tests/               # Selenium end-to-end suite
```

## How the data works

There's no Postgres here and that's on purpose. Every entity — businesses, leads,
campaigns, templates, drafts, sent emails, events — lives in its own CSV under
`data/`, read and written through a single thread-safe `CSVStore` with atomic
writes. It means you can open your data in a spreadsheet, back it up with `cp`, and
never think about a migration. The files are created automatically the first time
the app writes to them, so a fresh clone just works.

## Testing

There are two layers of tests:

- **Unit tests** (`tests/unit/`) — fast, pure-Python checks for the service
  layer: the thread-safe `CSVStore`, lead normalization/scoring, template
  rendering and the MJML fallback compiler, email send (mocked), and content
  blocks. They need no browser and no network.
- **End-to-end tests** (`tests/e2e/`, `tests/test_0*.py`) — a Selenium suite
  covering navigation, dashboard, leads, campaigns, templates, drafts, tools,
  and settings, driven through page objects.

Install the dev dependencies and run everything with pytest:

```bash
pip install -r requirements-dev.txt
pytest tests/unit          # fast unit suite, runs anywhere
pytest tests/              # everything (e2e needs Chrome + selenium)
```

If `selenium` isn't installed the browser suites are skipped automatically, so
`pytest tests/` still runs the unit suite cleanly in a headless CI. The e2e
suite boots the app on its own test port and its own throwaway data directory,
so it never touches your real CSVs.

## A/B testing

A tiny, dependency-free experiment harness is built in so you can test copy,
layouts, or CTAs without reaching for a third-party service.

**Assigning a variant** (in any template) — assignment is deterministic and
sticky per anonymous visitor, so a given person always sees the same variant:

```jinja
{% set cta = ab_variant('signup_cta', ['Get started', 'Try it free']) %}
<button data-ab-goal="signup_cta" data-ab-variant="{{ cta }}">{{ cta }}</button>
```

An optional traffic split is supported: `ab_variant('price_test', ['A', 'B'], [0.9, 0.1])`.

**Recording a conversion** — any element carrying `data-ab-goal` reports a
conversion when clicked (the bundled hook needs no setup), or call it directly:

```js
abTrack('signup_cta', 'Try it free', 'conversion');
```

`POST /ab/track` is the underlying event hook and `GET /ab/results` returns
aggregated exposures, conversions, and conversion rate per variant as JSON.
Everything is stored in `data/ab_events.csv` through the same `CSVStore`.

## Live demo

Live demo — deploying soon.

---

Made with care (and a lot of coffee) for people who'd rather personalize a hundred
emails than blast one. Happy sending.
