---
name: run-a-campaign
description: Take leads to approved, sent emails in the AI email marketing studio, safely, with real keys or local mocks, and where each step lives in the code.
---
# Run a campaign

- Run it: `uvx logicpacks@latest add github.com/waleedsworld/ai-email-marketing --clone`, then `./lp-mock.sh &` and
  `./lp-run.sh python3 app.py`, open http://127.0.0.1:5005/ . With no keys, point `KIRO_BASE_URL=http://127.0.0.1:4010/anthropic`
  and `APIFY_BASE_URL=http://127.0.0.1:4010/generic` at the local stateful mock, and turn on Settings -> Mock email so sends
  are simulated (verified 2026-12-05: AI drafts from the mock, send returns a mock message id).
- Flow: Leads (import CSV or "Fetch from Apify") -> AI enrichment and score (`services/ai_service.py`, `AIService`)
  -> Drafts (`compose_email_for_lead`) -> approve -> Outbox -> send (`services/email_service.py`, `EmailService.send_email`).
- Nothing sends without an approved draft. Never point a real Brevo key at a list you have not been given.
- Data: flat CSV files in `data/`; only made-up demo people belong in git.
