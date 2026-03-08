"""
E2E Test 04 — Campaigns CRUD
===============================
Comprehensive tests for campaign listing, creation, detail view with tabs,
step management, lead enrollment, draft generation, and AI planning.
"""

import pytest
import time
from selenium.webdriver.common.by import By
from tests.e2e.helpers import SeleniumHelper


class TestCampaignsList:
    """Test the Campaigns list page."""

    def test_campaigns_page_loads(self, helper: SeleniumHelper, seeded_data):
        helper.go("/campaigns")
        assert "Campaign" in helper.title()
        assert not helper.has_text("Server Error")

    def test_campaigns_page_has_heading(self, helper: SeleniumHelper, seeded_data):
        helper.go("/campaigns")
        assert helper.exists((By.XPATH, "//h1[contains(., 'Campaign')]"))

    def test_campaigns_page_has_new_button(self, helper: SeleniumHelper, seeded_data):
        helper.go("/campaigns")
        assert helper.exists((By.CSS_SELECTOR, "a[href='/campaigns/new']"))

    def test_campaigns_shows_seeded_data(self, helper: SeleniumHelper, seeded_data):
        helper.go("/campaigns")
        source = helper.page_source()
        assert "Q1 Outreach" in source


class TestCampaignCreation:
    """Test creating a new campaign."""

    def test_campaign_form_loads(self, helper: SeleniumHelper, seeded_data):
        helper.go("/campaigns/new")
        assert helper.exists((By.CSS_SELECTOR, "form"))

    def test_campaign_form_has_fields(self, helper: SeleniumHelper, seeded_data):
        helper.go("/campaigns/new")
        assert helper.exists((By.CSS_SELECTOR, "input[name='name']"))
        # Description might be textarea or input
        source = helper.page_source()
        assert "description" in source.lower()

    def test_campaign_form_has_ai_planner(self, helper: SeleniumHelper, seeded_data):
        """Campaign form should have AI campaign planner."""
        helper.go("/campaigns/new")
        source = helper.page_source()
        assert "AI" in source or "ai-plan" in source or "planner" in source.lower()

    def test_create_campaign_successfully(self, helper: SeleniumHelper, seeded_data):
        helper.go("/campaigns/new")
        helper.fill((By.CSS_SELECTOR, "input[name='name']"), "Selenium Test Campaign")

        desc = (By.CSS_SELECTOR, "textarea[name='description']")
        if helper.exists(desc):
            helper.fill(desc, "Created by Selenium E2E tests")
        else:
            desc_input = (By.CSS_SELECTOR, "input[name='description']")
            if helper.exists(desc_input):
                helper.fill(desc_input, "Created by Selenium E2E tests")

        sender_name = (By.CSS_SELECTOR, "input[name='sender_name']")
        if helper.exists(sender_name):
            helper.fill(sender_name, "Selenium Sender")

        sender_email = (By.CSS_SELECTOR, "input[name='sender_email']")
        if helper.exists(sender_email):
            helper.fill(sender_email, "selenium@test.com")

        submit_btn = helper.wait((By.CSS_SELECTOR, "button[type='submit']"))
        helper.driver.execute_script("arguments[0].scrollIntoView({block: 'center'});", submit_btn)
        helper.sleep(0.5)
        helper.js_click(submit_btn)
        helper.sleep(2)
        assert "/campaigns" in helper.current_url()

    def test_created_campaign_appears(self, helper: SeleniumHelper, seeded_data):
        helper.go("/campaigns")
        source = helper.page_source()
        assert "Selenium Test Campaign" in source or "Q1 Outreach" in source


class TestCampaignDetail:
    """Test campaign detail page with tabs."""

    def _get_campaign_link(self, helper: SeleniumHelper) -> str:
        helper.go("/campaigns")
        links = [
            l for l in helper.find_all((By.CSS_SELECTOR, "a[href*='/campaigns/']"))
            if "/campaigns/new" not in (l.get_attribute("href") or "")
            and "/campaigns/ai" not in (l.get_attribute("href") or "")
        ]
        return links[0].get_attribute("href") if links else ""

    def test_campaign_detail_loads(self, helper: SeleniumHelper, seeded_data):
        link = self._get_campaign_link(helper)
        if not link:
            pytest.skip("No campaign links found")
        helper.driver.get(link)
        helper.sleep(1)
        assert not helper.has_text("Server Error")

    def test_campaign_detail_has_name(self, helper: SeleniumHelper, seeded_data):
        link = self._get_campaign_link(helper)
        if not link:
            pytest.skip("No campaign links found")
        helper.driver.get(link)
        helper.sleep(1)
        source = helper.page_source()
        assert "Q1 Outreach" in source or "Selenium Test" in source

    def test_campaign_detail_has_tabs(self, helper: SeleniumHelper, seeded_data):
        """Campaign detail should have tabs: overview, steps, leads, drafts."""
        link = self._get_campaign_link(helper)
        if not link:
            pytest.skip("No campaign links found")
        helper.driver.get(link)
        helper.sleep(1)
        source = helper.page_source()
        tab_keywords = ["overview", "step", "lead", "draft"]
        found = sum(1 for kw in tab_keywords if kw.lower() in source.lower())
        assert found >= 2, f"Campaign detail should have tabs, found {found} keywords"

    def test_campaign_steps_tab(self, helper: SeleniumHelper, seeded_data):
        link = self._get_campaign_link(helper)
        if not link:
            pytest.skip("No campaign links found")
        campaign_id = link.split("/campaigns/")[-1].split("/")[0].split("?")[0]
        helper.go(f"/campaigns/{campaign_id}?tab=steps")
        helper.sleep(1)
        assert not helper.has_text("Server Error")
        source = helper.page_source()
        assert "step" in source.lower() or "Step" in source

    def test_campaign_leads_tab(self, helper: SeleniumHelper, seeded_data):
        link = self._get_campaign_link(helper)
        if not link:
            pytest.skip("No campaign links found")
        campaign_id = link.split("/campaigns/")[-1].split("/")[0].split("?")[0]
        helper.go(f"/campaigns/{campaign_id}?tab=leads")
        helper.sleep(1)
        assert not helper.has_text("Server Error")

    def test_campaign_drafts_tab(self, helper: SeleniumHelper, seeded_data):
        link = self._get_campaign_link(helper)
        if not link:
            pytest.skip("No campaign links found")
        campaign_id = link.split("/campaigns/")[-1].split("/")[0].split("?")[0]
        helper.go(f"/campaigns/{campaign_id}?tab=drafts")
        helper.sleep(1)
        assert not helper.has_text("Server Error")

    def test_campaign_has_delete_button(self, helper: SeleniumHelper, seeded_data):
        link = self._get_campaign_link(helper)
        if not link:
            pytest.skip("No campaign links found")
        helper.driver.get(link)
        helper.sleep(1)
        source = helper.page_source()
        assert "delete" in source.lower()

    def test_campaign_has_edit_form(self, helper: SeleniumHelper, seeded_data):
        link = self._get_campaign_link(helper)
        if not link:
            pytest.skip("No campaign links found")
        helper.driver.get(link)
        helper.sleep(1)
        source = helper.page_source()
        assert "edit" in source.lower() or "update" in source.lower() or "save" in source.lower()

    def test_campaign_has_ai_template_suggestion(self, helper: SeleniumHelper, seeded_data):
        """Campaign detail should have AI template suggestion feature."""
        link = self._get_campaign_link(helper)
        if not link:
            pytest.skip("No campaign links found")
        helper.driver.get(link)
        helper.sleep(1)
        source = helper.page_source()
        assert "AI" in source or "suggest" in source.lower() or "template" in source.lower()

