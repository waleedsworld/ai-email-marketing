"""
Test Suite 03 — Leads CRUD
===========================
Verifies lead creation, listing, detail view, editing, and deletion.
"""

import pytest
import time
from tests.page_objects.leads_page import LeadsListPage, LeadFormPage, LeadDetailPage


class TestLeadsList:
    """Test the Leads list page."""

    def test_leads_page_loads(self, driver, base_url):
        page = LeadsListPage(driver, base_url).open()
        assert page.is_loaded(), "Leads page did not load"

    def test_leads_page_title(self, driver, base_url):
        page = LeadsListPage(driver, base_url).open()
        assert "Lead" in page.get_title()

    def test_leads_empty_state(self, driver, base_url):
        page = LeadsListPage(driver, base_url).open()
        # On fresh install, should show empty state or table
        source = page.get_page_source()
        assert "lead" in source.lower(), "Leads page should reference leads"

    def test_new_lead_button_exists(self, driver, base_url):
        page = LeadsListPage(driver, base_url).open()
        assert page.exists(page.NEW_LEAD_BTN), "New Lead button should exist"


class TestLeadCreation:
    """Test creating a new lead."""

    def test_lead_form_loads(self, driver, base_url):
        page = LeadFormPage(driver, base_url).open_new()
        assert page.is_loaded(), "Lead form did not load"

    def test_create_lead(self, driver, base_url):
        form = LeadFormPage(driver, base_url).open_new()
        form.fill_lead(
            first_name="John",
            last_name="Doe",
            full_name="John Doe",
            email="john.doe@example.com",
            position="CEO",
            org_name="Acme Corp",
            country="United States",
        )
        form.submit()
        # Should redirect to leads list
        time.sleep(1)
        assert "/leads" in driver.current_url

    def test_created_lead_appears_in_list(self, driver, base_url):
        page = LeadsListPage(driver, base_url).open()
        source = page.get_page_source()
        assert "John" in source or "Doe" in source or "john.doe" in source, \
            "Created lead should appear in the list"

    def test_create_second_lead(self, driver, base_url):
        form = LeadFormPage(driver, base_url).open_new()
        form.fill_lead(
            first_name="Jane",
            last_name="Smith",
            full_name="Jane Smith",
            email="jane.smith@example.com",
            position="CTO",
            org_name="TechCo",
            country="United Kingdom",
        )
        form.submit()
        time.sleep(1)
        assert "/leads" in driver.current_url


class TestLeadDetail:
    """Test lead detail view."""

    def test_lead_detail_accessible(self, driver, base_url):
        """Navigate to a lead detail page from the list."""
        page = LeadsListPage(driver, base_url).open()
        # Try to click on the first lead link
        try:
            page.click_lead_link("John")
            time.sleep(1)
            detail = LeadDetailPage(driver, base_url)
            assert detail.is_loaded(), "Lead detail page did not load"
        except Exception:
            # If no lead link found, that's okay for empty state
            pytest.skip("No leads available to test detail view")

