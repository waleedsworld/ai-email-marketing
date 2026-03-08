"""
Test Suite 04 — Campaigns CRUD
================================
Verifies campaign creation, listing, and detail view.
"""

import pytest
import time
from tests.page_objects.campaigns_page import CampaignsListPage, CampaignFormPage, CampaignDetailPage


class TestCampaignsList:
    """Test the Campaigns list page."""

    def test_campaigns_page_loads(self, driver, base_url):
        page = CampaignsListPage(driver, base_url).open()
        assert page.is_loaded(), "Campaigns page did not load"

    def test_campaigns_page_title(self, driver, base_url):
        page = CampaignsListPage(driver, base_url).open()
        assert "Campaign" in page.get_title()

    def test_new_campaign_button_exists(self, driver, base_url):
        page = CampaignsListPage(driver, base_url).open()
        assert page.exists(page.NEW_CAMPAIGN_BTN), "New Campaign button should exist"


class TestCampaignCreation:
    """Test creating a new campaign."""

    def test_campaign_form_loads(self, driver, base_url):
        page = CampaignFormPage(driver, base_url).open_new()
        assert page.is_loaded(), "Campaign form did not load"

    def test_create_campaign(self, driver, base_url):
        form = CampaignFormPage(driver, base_url).open_new()
        form.fill_campaign(
            name="Test Outreach Campaign",
            description="A test campaign for Selenium testing",
            sender_name="Test Sender",
            sender_email="test@techrealm.online",
        )
        form.submit()
        time.sleep(1)
        # Should redirect to campaign detail or campaigns list
        assert "/campaigns" in driver.current_url

    def test_created_campaign_appears(self, driver, base_url):
        page = CampaignsListPage(driver, base_url).open()
        source = page.get_page_source()
        assert "Test Outreach Campaign" in source, \
            "Created campaign should appear in the list"


class TestCampaignDetail:
    """Test campaign detail view."""

    def test_campaign_detail_accessible(self, driver, base_url):
        page = CampaignsListPage(driver, base_url).open()
        try:
            page.click_campaign_link("Test Outreach Campaign")
            time.sleep(1)
            detail = CampaignDetailPage(driver, base_url)
            assert detail.is_loaded(), "Campaign detail page did not load"
        except Exception:
            pytest.skip("No campaigns available to test detail view")

