# AGENTS.md

AI email marketing studio: a Flask + htmx app that finds leads, enriches them with AI, drafts personalised emails,
routes them through an approval step and sends them through Brevo. Storage is flat CSV files.

<!-- logicpacks:start -->
## LogicPacks: how to run and change this repo
Run: `uvx logicpacks@latest add github.com/waleedsworld/ai-email-marketing --clone`, then `./lp-mock.sh &` and
`KIRO_BASE_URL=http://127.0.0.1:4010/anthropic APIFY_BASE_URL=http://127.0.0.1:4010/generic ./lp-run.sh python3 app.py`
(no account; real keys or local stateful mocks; turn on Settings -> Mock email for offline sends). Rules: `.logicpacks/rules.yaml`.
- Keys (names only): BREVO_API_KEY, APIFY_API_KEY, KIRO_API_KEY. All optional; the app degrades to mocks.
- Maintainer review: `services/email_service.py` (sends real email), `data/**` (demo data only).
- Super Skill `run-a-campaign`: `.logicpacks/skills/run-a-campaign/SKILL.md`
- Before you finish: `python3 -m pytest -q -m unit`.
<!-- logicpacks:end -->
