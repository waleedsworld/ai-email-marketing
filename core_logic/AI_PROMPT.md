# Core Logic — AI Context Prompt

## Overview

This folder contains the **working core logic** for a lead generation, LinkedIn scraping, AI chat, and web-reading toolkit. All modules below are **tested and functional**. Use them as the foundation when building on top of this system.

---

## Modules

### 1. `main.py` — Lead Scraper API Server (Port 5050)

**Status: Working (with fallback strategy — see below)**

A Flask REST API that finds business leads using filters like country, seniority, industry, job title, company size, revenue, and more. Returns full contact data including verified emails.

**Data Source Strategy:**
- **Primary:** Uses the **Apify "Leads Scraper PPE"** actor (`peakydev~leads-scraper-ppe`) via the Apify API to fetch live lead data in real-time. This is the preferred source when the API is available and the account has remaining credits/quota.
- **Fallback:** If the Apify actor fails (e.g., quota exceeded, API timeout, rate limiting, network error, or credits exhausted), the system should **fall back to reading from a local CSV file** (`leads_output.csv`). This CSV serves as a cached/pre-scraped dataset that can be filtered and served to clients even when the live API is unavailable.

**When building on this module, implement the fallback like this:**
1. Attempt the Apify API call first.
2. If it raises any error (HTTPError, RuntimeError for quota, TimeoutError, ConnectionError), catch it and log the failure reason.
3. Load `leads_output.csv` as the fallback data source.
4. Apply the same filters (country, seniority, industry, etc.) against the CSV data in-memory.
5. Return the filtered results to the client, with a flag indicating the data came from cache (e.g., `"source": "cache"` vs `"source": "live"`).

**Key endpoints:**
- `POST /leads` — Fetch leads as JSON
- `POST /leads/csv` — Fetch leads and return CSV download
- `POST /leads/save-csv` — Fetch leads and save CSV to disk
- `POST /leads/async` — Start an async actor run
- `GET /run/<run_id>` — Check async run status
- `GET /run/<run_id>/results` — Get results from a finished run

**Supported filters:**
- `totalResults` (int, 100–30000)
- `firstName`, `lastName` (string)
- `personTitle` (list, max 100)
- `seniority` (list): Founder, Chairman, President, CEO, C-Level, VP, Director, Manager, Senior, Entry-Level, Intern
- `functional` (list): Admin, Analytics, Engineering, Finance, Marketing, Sales, etc.
- `companyEmployeeSize` (list): "0 - 1", "2 - 10", "11 - 50", "51 - 200", etc.
- `personCountry`, `personState`, `companyCountry`, `companyState` (list)
- `industry`, `industryKeywords` (list)
- `revenue` (list): "< 1M", "1M-10M", "11M-100M", etc.
- `contactEmailStatus`: "verified"
- `includeEmails` (bool)

---

### 2. `linkedin_scraper.py` — LinkedIn Profile Scraper API Server (Port 5051)

**Status: Working ✅**

A Flask REST API that scrapes public LinkedIn profiles using the **Apify "LinkedIn Profile Scraper"** actor (`crawlkit~best-linkedin-profile-scraper`). Given a LinkedIn profile URL, it returns structured data: name, headline, location, experience, education, skills, articles, recommendations, similar profiles, and more.

**Key endpoints:**
- `POST /scrape` — Scrape a profile (returns JSON)
- `POST /scrape/csv` — Scrape and return CSV
- `POST /scrape/save-json` — Scrape and save JSON to disk
- `POST /scrape/save-csv` — Scrape and save CSV to disk
- `POST /scrape/async` — Start async scrape
- `GET /run/<run_id>` — Check run status
- `GET /run/<run_id>/results` — Get results
- `GET /run/<run_id>/output` — Get full key-value store output

**Input:**
- `url` (string, required): Full LinkedIn profile URL (e.g., `https://www.linkedin.com/in/username`)
- `use_cache` (bool, optional, default: true): Use cached data to reduce costs
- `maximum_cache_age` (int, optional, default: 2592000): Max cache age in seconds (30 days)

---

### 3. `kiro_chat.py` — Claude AI Chat via Kiro Proxy

**Status: Working ✅**

A CLI tool that sends messages to **Claude** (Anthropic) through the **Kiro proxy** (`api.kiro.cheap`). Kiro forces extended thinking on all models, so this module handles extracting only text blocks from responses (skipping thinking blocks).

**Modes:**
- **One-shot:** `python kiro_chat.py "Your question here"`
- **Interactive:** `python kiro_chat.py` (starts a chat loop)

**Key function:**
- `call_kiro(prompt, system_prompt, model, max_tokens, retries)` → returns the text response string

**Config:**
- Model: `claude-sonnet-4-20250514`
- Max tokens: 8192
- Requires `KIRO_API_KEY` in `.env`

---

### 4. `jina_reader.py` — Web Page to Markdown Converter

**Status: Working ✅**

A utility that uses the **Jina Reader API** (`r.jina.ai`) to fetch any URL and convert it into clean, LLM-friendly Markdown. Useful for feeding web page content into AI models for analysis or summarization.

**Usage:** `python jina_reader.py <url>`

**Key function:**
- `fetch_as_markdown(url)` → returns the page content as a Markdown string

---

### 5. `leads_output.csv` — Cached Lead Data

**Status: Placeholder (empty) — populate after first successful Apify run**

This CSV file serves as the **fallback data source** for the lead scraper (`main.py`). After a successful Apify lead scrape, the results are saved here. If the Apify API is unavailable on subsequent requests, the system reads from this file instead.

---

### 6. `hooks.json` — Webhook Configuration

**Status: Placeholder (empty)**

Configuration file for webhook integrations. The tested webhook endpoint is:
`https://webhook.site/069b0395-b1ea-4316-8781-6599da26adce`

---

### 7. `requirements.txt` — Python Dependencies

```
flask==3.1.0
requests==2.32.3
python-dotenv==1.0.1
```

---

## Environment Variables (`.env`)

The following keys are required in the `.env` file at the project root:

| Variable | Purpose |
|---|---|
| `APIFY_API_KEY` | Apify API token for lead scraping and LinkedIn scraping |
| `KIRO_API_KEY` | Kiro proxy API key for Claude AI chat |
| `BREVOAPI_KE` | Brevo (Sendinblue) API key for sending emails |

---

## Email Integration

**Brevo API** is configured and tested for sending emails from the **techrealm.online** domain.

- **Sender:** `noreply@techrealm.online` (TechRealm)
- **API:** Brevo v3 SMTP (`https://api.brevo.com/v3/smtp/email`)
- **Status:** Working ✅ — tested successfully sending to `ajmalwaleed107@gmail.com`

---

## Architecture Summary

```
core_logic/
├── main.py                 # Lead Scraper API (Apify primary → CSV fallback)
├── linkedin_scraper.py     # LinkedIn Profile Scraper API
├── kiro_chat.py            # Claude AI Chat CLI (via Kiro proxy)
├── jina_reader.py          # Web-to-Markdown converter (via Jina)
├── leads_output.csv        # Fallback CSV data for lead scraper
├── hooks.json              # Webhook configuration
├── requirements.txt        # Python dependencies
└── AI_PROMPT.md            # This file — context for AI assistants
```

## Key Design Principle for Lead Scraper

> **Apify First, CSV Fallback.**
>
> Always attempt the live Apify API call first for fresh, real-time data. If it fails for ANY reason (quota, timeout, network, credits), gracefully fall back to the local `leads_output.csv` file. Filter the CSV data in-memory using the same filter parameters. Always indicate to the client whether the response came from `"live"` (Apify) or `"cache"` (CSV) so downstream consumers know the data freshness.

