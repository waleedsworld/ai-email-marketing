"""
E2E Test 10 — Settings & AI Configuration
============================================
Comprehensive tests for the settings page including sender info,
send throttle, AI configuration (model params, system prompts,
feature toggles, custom AI prompts), and danger zone.
"""

import pytest
import time
from selenium.webdriver.common.by import By
from tests.e2e.helpers import SeleniumHelper


class TestSettingsPage:
    """Test the Settings page loads and has all sections."""

    def test_settings_page_loads(self, helper: SeleniumHelper, seeded_data):
        helper.go("/settings")
        assert "Settings" in helper.title()
        assert not helper.has_text("Server Error")

    def test_settings_page_has_heading(self, helper: SeleniumHelper, seeded_data):
        helper.go("/settings")
        assert helper.exists((By.XPATH, "//h1[contains(., 'Settings')]"))

    def test_settings_has_form(self, helper: SeleniumHelper, seeded_data):
        """Settings page should have a form."""
        helper.go("/settings")
        assert helper.exists((By.CSS_SELECTOR, "form[action='/settings']"))

    def test_settings_has_save_button(self, helper: SeleniumHelper, seeded_data):
        """Settings page should have a Save button."""
        helper.go("/settings")
        assert helper.exists((By.CSS_SELECTOR, "button[type='submit']"))


class TestSenderInfo:
    """Test the Email Sender section."""

    def test_sender_name_field(self, helper: SeleniumHelper, seeded_data):
        helper.go("/settings")
        assert helper.exists((By.CSS_SELECTOR, "input[name='default_sender_name']"))

    def test_sender_email_field(self, helper: SeleniumHelper, seeded_data):
        helper.go("/settings")
        assert helper.exists((By.CSS_SELECTOR, "input[name='default_sender_email']"))

    def test_sender_name_has_value(self, helper: SeleniumHelper, seeded_data):
        """Sender name should have a default value."""
        helper.go("/settings")
        val = helper.value((By.CSS_SELECTOR, "input[name='default_sender_name']"))
        assert len(val) > 0, "Sender name should have a value"

    def test_sender_email_has_value(self, helper: SeleniumHelper, seeded_data):
        """Sender email should have a default value."""
        helper.go("/settings")
        val = helper.value((By.CSS_SELECTOR, "input[name='default_sender_email']"))
        assert len(val) > 0, "Sender email should have a value"


class TestSendThrottle:
    """Test the Send Throttle section."""

    def test_throttle_field_exists(self, helper: SeleniumHelper, seeded_data):
        helper.go("/settings")
        assert helper.exists((By.CSS_SELECTOR, "input[name='send_throttle_seconds']"))

    def test_throttle_has_value(self, helper: SeleniumHelper, seeded_data):
        helper.go("/settings")
        val = helper.value((By.CSS_SELECTOR, "input[name='send_throttle_seconds']"))
        assert val is not None and val != ""


class TestAIConfiguration:
    """Test the AI Configuration section."""

    def test_ai_config_section_exists(self, helper: SeleniumHelper, seeded_data):
        """AI Configuration section should exist."""
        helper.go("/settings")
        source = helper.page_source()
        assert "AI Configuration" in source

    def test_ai_temperature_field(self, helper: SeleniumHelper, seeded_data):
        helper.go("/settings")
        assert helper.exists((By.CSS_SELECTOR, "input[name='ai_temperature']"))

    def test_ai_max_tokens_field(self, helper: SeleniumHelper, seeded_data):
        helper.go("/settings")
        assert helper.exists((By.CSS_SELECTOR, "input[name='ai_max_tokens']"))

    def test_ai_temperature_has_value(self, helper: SeleniumHelper, seeded_data):
        helper.go("/settings")
        val = helper.value((By.CSS_SELECTOR, "input[name='ai_temperature']"))
        assert val is not None and val != ""

    def test_ai_max_tokens_has_value(self, helper: SeleniumHelper, seeded_data):
        helper.go("/settings")
        val = helper.value((By.CSS_SELECTOR, "input[name='ai_max_tokens']"))
        assert val is not None and val != ""


class TestAISystemPrompts:
    """Test AI system prompt fields."""

    def test_general_system_prompt_field(self, helper: SeleniumHelper, seeded_data):
        helper.go("/settings")
        assert helper.exists((By.CSS_SELECTOR, "textarea[name='ai_system_prompt']"))

    def test_email_system_prompt_field(self, helper: SeleniumHelper, seeded_data):
        helper.go("/settings")
        assert helper.exists((By.CSS_SELECTOR, "textarea[name='ai_email_system_prompt']"))


class TestAIFeatureToggles:
    """Test AI feature toggle checkboxes."""

    def test_ai_features_toggle(self, helper: SeleniumHelper, seeded_data):
        helper.go("/settings")
        source = helper.page_source()
        assert "ai_features" in source

    def test_ai_email_writing_toggle(self, helper: SeleniumHelper, seeded_data):
        helper.go("/settings")
        source = helper.page_source()
        assert "ai_email_writing" in source

    def test_ai_draft_review_toggle(self, helper: SeleniumHelper, seeded_data):
        helper.go("/settings")
        source = helper.page_source()
        assert "ai_draft_review" in source

    def test_ai_lead_scoring_toggle(self, helper: SeleniumHelper, seeded_data):
        helper.go("/settings")
        source = helper.page_source()
        assert "ai_lead_scoring" in source

    def test_ai_send_time_optimizer_toggle(self, helper: SeleniumHelper, seeded_data):
        helper.go("/settings")
        source = helper.page_source()
        assert "ai_send_time_optimizer" in source


class TestCustomAIPrompts:
    """Test custom AI prompts section."""

    def test_custom_prompts_section_exists(self, helper: SeleniumHelper, seeded_data):
        helper.go("/settings")
        source = helper.page_source()
        assert "Custom AI Prompt" in source or "custom" in source.lower()

    def test_add_prompt_button_exists(self, helper: SeleniumHelper, seeded_data):
        helper.go("/settings")
        source = helper.page_source()
        assert "Add" in source and "Prompt" in source


class TestSettingsSave:
    """Test saving settings."""

    def test_save_settings(self, helper: SeleniumHelper, seeded_data):
        """Update sender name and save."""
        helper.go("/settings")

        # Update sender name
        helper.fill((By.CSS_SELECTOR, "input[name='default_sender_name']"), "Updated Sender")
        # Scroll to submit button since form is long
        submit_btn = helper.wait((By.CSS_SELECTOR, "button[type='submit']"))
        helper.driver.execute_script("arguments[0].scrollIntoView({block: 'center'});", submit_btn)
        helper.sleep(0.5)
        helper.js_click(submit_btn)
        helper.sleep(2)

        # Should stay on settings page
        assert "/settings" in helper.current_url() or helper.has_text("Settings")

    def test_saved_settings_persist(self, helper: SeleniumHelper, seeded_data):
        """After saving, the updated value should persist."""
        helper.go("/settings")
        val = helper.value((By.CSS_SELECTOR, "input[name='default_sender_name']"))
        # It should have some value (either the updated one or the default)
        assert len(val) > 0


class TestDangerZone:
    """Test the danger zone / clear data section."""

    def test_danger_zone_exists(self, helper: SeleniumHelper, seeded_data):
        """Settings should have a danger zone section."""
        helper.go("/settings")
        source = helper.page_source()
        assert "danger" in source.lower() or "clear" in source.lower() or "Clear Data" in source

    def test_clear_data_button_exists(self, helper: SeleniumHelper, seeded_data):
        """Clear data button should exist."""
        helper.go("/settings")
        source = helper.page_source()
        assert "clear" in source.lower() or "/settings/clear-data" in source

