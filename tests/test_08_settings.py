"""
Test Suite 08 — Settings
==========================
Verifies settings page loads and form submission works.
"""

import pytest
import time
from tests.page_objects.settings_page import SettingsPage


class TestSettings:
    """Test the Settings page."""

    def test_settings_page_loads(self, driver, base_url):
        page = SettingsPage(driver, base_url).open()
        assert page.is_loaded(), "Settings page did not load"

    def test_settings_page_title(self, driver, base_url):
        page = SettingsPage(driver, base_url).open()
        assert "Settings" in page.get_title()

    def test_settings_has_form(self, driver, base_url):
        page = SettingsPage(driver, base_url).open()
        assert page.exists(page.FORM), "Settings should have a form"

    def test_settings_has_sender_fields(self, driver, base_url):
        page = SettingsPage(driver, base_url).open()
        assert page.exists(page.SENDER_NAME), "Settings should have sender name field"
        assert page.exists(page.SENDER_EMAIL), "Settings should have sender email field"

    def test_settings_has_toggles(self, driver, base_url):
        page = SettingsPage(driver, base_url).open()
        assert page.exists(page.MOCK_EMAIL_TOGGLE), "Settings should have mock email toggle"

    def test_settings_has_danger_zone(self, driver, base_url):
        page = SettingsPage(driver, base_url).open()
        assert page.has_danger_zone(), "Settings should have a danger zone"

    def test_save_settings(self, driver, base_url):
        page = SettingsPage(driver, base_url).open()
        page.set_sender_name("Updated Sender")
        page.save_settings()
        time.sleep(1)
        # After save, should redirect back to settings
        assert "/settings" in driver.current_url

    def test_settings_persisted(self, driver, base_url):
        page = SettingsPage(driver, base_url).open()
        sender_name = page.get_sender_name()
        assert sender_name == "Updated Sender", \
            f"Expected 'Updated Sender', got '{sender_name}'"

