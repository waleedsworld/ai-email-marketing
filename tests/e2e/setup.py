"""
Test Data Seeding — Creates all required test data via direct API calls.
=========================================================================
Seeds businesses, leads, campaigns, templates, drafts, and sent emails
so that E2E tests have data to work with.
"""

import requests
import time


class TestDataSeeder:
    """Seeds test data via HTTP requests to the running Flask app."""

    def __init__(self, base_url: str):
        self.base_url = base_url
        self.session = requests.Session()
        # Store created entity IDs for later reference
        self.business_id = ""
        self.lead_ids: list[str] = []
        self.campaign_id = ""
        self.template_id = ""
        self.draft_ids: list[str] = []

    def seed_all(self):
        """Run all seeding steps in dependency order."""
        self.seed_business()
        self.seed_leads()
        self.seed_templates()
        self.seed_campaigns()
        return self

    def seed_business(self):
        """Create a test business."""
        resp = self.session.post(f"{self.base_url}/businesses/new", data={
            "name": "E2E Test Corp",
            "domain": "e2etest.com",
            "industry": "Technology",
            "description": "A test business for E2E testing",
            "what_they_sell": "SaaS Products",
            "sender_name": "E2E Tester",
            "sender_email": "test@e2etest.com",
        }, allow_redirects=True)
        assert resp.status_code == 200, f"Failed to create business: {resp.status_code}"

        # Extract business_id from the redirect URL or page content
        if "/businesses/" in resp.url:
            self.business_id = resp.url.split("/businesses/")[-1].split("/")[0].split("?")[0]

        # If we didn't get the ID from URL, try to find it from the businesses list
        if not self.business_id:
            resp2 = self.session.get(f"{self.base_url}/businesses")
            if "E2E Test Corp" in resp2.text:
                # The business was created, we'll pick it up from the session
                pass

    def seed_leads(self):
        """Create test leads."""
        leads_data = [
            {
                "first_name": "Alice",
                "last_name": "Johnson",
                "full_name": "Alice Johnson",
                "email": "alice@techcorp.com",
                "position": "CEO",
                "org_name": "TechCorp",
                "country": "United States",
                "seniority": "c_suite",
                "linkedin_url": "https://linkedin.com/in/alicejohnson",
                "website": "https://techcorp.com",
            },
            {
                "first_name": "Bob",
                "last_name": "Smith",
                "full_name": "Bob Smith",
                "email": "bob@startupinc.com",
                "position": "CTO",
                "org_name": "StartupInc",
                "country": "United Kingdom",
                "seniority": "c_suite",
                "linkedin_url": "https://linkedin.com/in/bobsmith",
                "website": "https://startupinc.com",
            },
            {
                "first_name": "Carol",
                "last_name": "Williams",
                "full_name": "Carol Williams",
                "email": "carol@enterprise.io",
                "position": "VP Marketing",
                "org_name": "Enterprise.io",
                "country": "Canada",
                "seniority": "vp",
            },
            {
                "first_name": "Dave",
                "last_name": "Brown",
                "full_name": "Dave Brown",
                "email": "dave@acme.com",
                "position": "Director of Sales",
                "org_name": "Acme Corp",
                "country": "Australia",
                "seniority": "director",
            },
        ]

        for lead_data in leads_data:
            resp = self.session.post(
                f"{self.base_url}/leads/new",
                data=lead_data,
                allow_redirects=True,
            )
            assert resp.status_code == 200, f"Failed to create lead: {resp.status_code}"

    def seed_templates(self):
        """Create test email templates."""
        templates_data = [
            {
                "name": "Cold Outreach v1",
                "subject": "Quick question about {{org_name}}",
                "category": "cold_outreach",
                "template_type": "html",
                "html_body": "<h1>Hi {{first_name}},</h1><p>I noticed {{org_name}} is doing great work. Would love to connect.</p><p>Best,<br>{{sender_name}}</p>",
                "text_body": "Hi {{first_name}},\n\nI noticed {{org_name}} is doing great work. Would love to connect.\n\nBest,\n{{sender_name}}",
            },
            {
                "name": "Follow-Up Template",
                "subject": "Following up - {{org_name}}",
                "category": "follow_up",
                "template_type": "html",
                "html_body": "<p>Hi {{first_name}},</p><p>Just following up on my previous email. Would love to hear your thoughts.</p>",
                "text_body": "Hi {{first_name}},\n\nJust following up on my previous email. Would love to hear your thoughts.",
            },
        ]

        for tmpl_data in templates_data:
            resp = self.session.post(
                f"{self.base_url}/templates/new",
                data=tmpl_data,
                allow_redirects=True,
            )
            assert resp.status_code == 200, f"Failed to create template: {resp.status_code}"

    def seed_campaigns(self):
        """Create a test campaign."""
        resp = self.session.post(f"{self.base_url}/campaigns/new", data={
            "name": "Q1 Outreach Campaign",
            "description": "Test campaign for E2E testing",
            "sender_name": "E2E Tester",
            "sender_email": "test@e2etest.com",
            "status": "active",
        }, allow_redirects=True)
        assert resp.status_code == 200, f"Failed to create campaign: {resp.status_code}"

        # Extract campaign_id from redirect URL
        if "/campaigns/" in resp.url:
            self.campaign_id = resp.url.split("/campaigns/")[-1].split("/")[0].split("?")[0]

    def verify_data(self) -> dict:
        """Verify all seeded data exists by checking list pages."""
        results = {}

        # Check leads
        resp = self.session.get(f"{self.base_url}/leads")
        results["leads_page"] = resp.status_code == 200
        results["leads_have_data"] = "Alice" in resp.text or "Bob" in resp.text

        # Check campaigns
        resp = self.session.get(f"{self.base_url}/campaigns")
        results["campaigns_page"] = resp.status_code == 200
        results["campaigns_have_data"] = "Q1 Outreach" in resp.text

        # Check templates
        resp = self.session.get(f"{self.base_url}/templates")
        results["templates_page"] = resp.status_code == 200
        results["templates_have_data"] = "Cold Outreach" in resp.text

        # Check businesses
        resp = self.session.get(f"{self.base_url}/businesses")
        results["businesses_page"] = resp.status_code == 200
        results["businesses_have_data"] = "E2E Test Corp" in resp.text

        return results

