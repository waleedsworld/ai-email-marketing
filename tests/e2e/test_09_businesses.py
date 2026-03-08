"""
E2E Test 09 — Business CRUD & Switcher
=========================================
Comprehensive tests for business listing, creation (manual & AI),
detail view, editing, deletion, and the business switcher.
"""

import pytest
import time
from selenium.webdriver.common.by import By
from tests.e2e.helpers import SeleniumHelper


class TestBusinessList:
    """Test the Businesses list page."""

    def test_businesses_page_loads(self, helper: SeleniumHelper, seeded_data):
        helper.go("/businesses")
        assert "Business" in helper.title()
        assert not helper.has_text("Server Error")

    def test_businesses_page_has_heading(self, helper: SeleniumHelper, seeded_data):
        helper.go("/businesses")
        assert helper.exists((By.XPATH, "//h1[contains(., 'Business')]"))

    def test_businesses_has_add_button(self, helper: SeleniumHelper, seeded_data):
        """Businesses page should have an Add Business button."""
        helper.go("/businesses")
        assert helper.exists((By.CSS_SELECTOR, "a[href*='/businesses/new']"))

    def test_businesses_shows_seeded_data(self, helper: SeleniumHelper, seeded_data):
        """After seeding, the test business should appear."""
        helper.go("/businesses")
        source = helper.page_source()
        assert "E2E Test Corp" in source

    def test_businesses_card_has_details(self, helper: SeleniumHelper, seeded_data):
        """Business cards should show name and domain."""
        helper.go("/businesses")
        source = helper.page_source()
        assert "e2etest.com" in source or "E2E Test Corp" in source

    def test_businesses_has_active_indicator(self, helper: SeleniumHelper, seeded_data):
        """Active business should be indicated."""
        helper.go("/businesses")
        source = helper.page_source()
        assert "Active" in source or "active" in source


class TestBusinessCreation:
    """Test creating a new business."""

    def test_business_new_page_loads(self, helper: SeleniumHelper, seeded_data):
        helper.go("/businesses/new")
        assert "Business" in helper.title() or "Add" in helper.title()
        assert not helper.has_text("Server Error")

    def test_business_new_has_ai_section(self, helper: SeleniumHelper, seeded_data):
        """Business new page should have AI-powered setup section."""
        helper.go("/businesses/new")
        source = helper.page_source()
        assert "AI" in source or "Extract" in source

    def test_business_new_has_url_input(self, helper: SeleniumHelper, seeded_data):
        """AI section should have a URL input."""
        helper.go("/businesses/new")
        assert helper.exists((By.CSS_SELECTOR, "input[name='website_url']"))

    def test_business_new_has_manual_form(self, helper: SeleniumHelper, seeded_data):
        """Business new page should have a manual form."""
        helper.go("/businesses/new")
        assert helper.exists((By.CSS_SELECTOR, "input[name='name']"))

    def test_business_new_manual_form_fields(self, helper: SeleniumHelper, seeded_data):
        """Manual form should have all required fields."""
        helper.go("/businesses/new")
        fields = ["name", "domain", "industry"]
        for field in fields:
            assert helper.exists((By.CSS_SELECTOR, f"input[name='{field}'], textarea[name='{field}']")), \
                f"Business form missing field: {field}"

    def test_create_business_manually(self, helper: SeleniumHelper, seeded_data):
        """Create a business using the manual form."""
        helper.go("/businesses/new")

        helper.fill((By.CSS_SELECTOR, "input[name='name']"), "Selenium Test Biz")
        if helper.exists((By.CSS_SELECTOR, "input[name='domain']")):
            helper.fill((By.CSS_SELECTOR, "input[name='domain']"), "seleniumtest.com")
        if helper.exists((By.CSS_SELECTOR, "input[name='industry']")):
            helper.fill((By.CSS_SELECTOR, "input[name='industry']"), "Testing")
        if helper.exists((By.CSS_SELECTOR, "textarea[name='description']")):
            helper.fill((By.CSS_SELECTOR, "textarea[name='description']"), "A business created by Selenium tests")
        if helper.exists((By.CSS_SELECTOR, "input[name='sender_name']")):
            helper.fill((By.CSS_SELECTOR, "input[name='sender_name']"), "Selenium Sender")
        if helper.exists((By.CSS_SELECTOR, "input[name='sender_email']")):
            helper.fill((By.CSS_SELECTOR, "input[name='sender_email']"), "sender@seleniumtest.com")

        # Find the manual form's submit button (not the AI one)
        submit_buttons = helper.find_all((By.CSS_SELECTOR, "button[type='submit']"))
        if len(submit_buttons) > 1:
            helper.click(submit_buttons[-1])  # Last submit is usually the manual form
        elif submit_buttons:
            helper.click(submit_buttons[0])

        helper.sleep(1)
        assert "/businesses" in helper.current_url()

    def test_created_business_appears(self, helper: SeleniumHelper, seeded_data):
        """The manually created business should appear in the list."""
        helper.go("/businesses")
        source = helper.page_source()
        assert "Selenium Test Biz" in source


class TestBusinessDetail:
    """Test business detail page."""

    def _get_business_link(self, helper: SeleniumHelper) -> str:
        """Find a business link from the list page."""
        helper.go("/businesses")
        links = [
            l for l in helper.find_all((By.CSS_SELECTOR, "a[href*='/businesses/']"))
            if "/businesses/new" not in (l.get_attribute("href") or "")
            and "/businesses/switch" not in (l.get_attribute("href") or "")
        ]
        return links[0].get_attribute("href") if links else ""

    def test_business_detail_loads(self, helper: SeleniumHelper, seeded_data):
        link = self._get_business_link(helper)
        if not link:
            pytest.skip("No business links found")
        helper.driver.get(link)
        helper.sleep(1)
        assert not helper.has_text("Server Error")

    def test_business_detail_has_name(self, helper: SeleniumHelper, seeded_data):
        link = self._get_business_link(helper)
        if not link:
            pytest.skip("No business links found")
        helper.driver.get(link)
        helper.sleep(1)
        source = helper.page_source()
        assert "E2E Test Corp" in source or "Selenium Test Biz" in source

    def test_business_detail_has_edit_form(self, helper: SeleniumHelper, seeded_data):
        """Business detail should have an edit form."""
        link = self._get_business_link(helper)
        if not link:
            pytest.skip("No business links found")
        helper.driver.get(link)
        helper.sleep(1)
        assert helper.exists((By.CSS_SELECTOR, "form"))

    def test_business_detail_has_delete_option(self, helper: SeleniumHelper, seeded_data):
        """Business detail should have a delete option."""
        link = self._get_business_link(helper)
        if not link:
            pytest.skip("No business links found")
        helper.driver.get(link)
        helper.sleep(1)
        source = helper.page_source()
        assert "delete" in source.lower() or "Delete" in source

    def test_business_detail_has_switch_button(self, helper: SeleniumHelper, seeded_data):
        """Business detail should have a switch/activate button."""
        link = self._get_business_link(helper)
        if not link:
            pytest.skip("No business links found")
        helper.driver.get(link)
        helper.sleep(1)
        source = helper.page_source()
        assert "switch" in source.lower() or "Switch" in source or "activate" in source.lower()


class TestBusinessSwitcher:
    """Test the business switcher in the sidebar."""

    def test_sidebar_has_business_switcher(self, helper: SeleniumHelper, seeded_data):
        """Sidebar should have a business switcher."""
        helper.go("/")
        source = helper.page_source()
        # Check for business switcher elements
        assert "business" in source.lower()

    def test_switch_business_endpoint_exists(self, helper: SeleniumHelper, seeded_data):
        """The switch business endpoint should be referenced."""
        helper.go("/businesses")
        source = helper.page_source()
        assert "switch" in source.lower() or "/businesses/switch" in source

