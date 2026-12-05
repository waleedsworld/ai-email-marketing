---
name: run-a-campaign
description: Take leads to approved, sent emails in the AI email marketing studio, safely, with real keys or local mocks, and where each step lives in the code.
---
# Run a campaign

- Run it: `uvx logicpacks@latest add github.com/waleedsworld/ai-email-marketing --clone`, then `./lp-mock.sh &` and
  `./lp-run.sh python3 app.py`, open http://127.0.0.1:5005/ . With no keys, Brevo, Apify and Claude calls go to the local
  stateful mock; turn on "Mock email" in Settings for a fully offline run.
- Flow: Leads (import CSV or "Fetch from Apify") -> AI enrichment and score (`services/ai_service.py`, `AIService`)
  -> Drafts (`compose_email_for_lead`) -> approve -> Outbox -> send (`services/email_service.py`, `EmailService.send_email`).
- Nothing sends without an approved draft. Never point a real Brevo key at a list you have not been given.
- Data: flat CSV files in `data/`; only made-up demo people belong in git.
