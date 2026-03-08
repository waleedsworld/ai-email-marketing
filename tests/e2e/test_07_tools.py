"""
E2E Test 07 — Tools: AI Chat, Jina Reader, LinkedIn Tester
=============================================================
Comprehensive tests for all three tool pages, including form
interactions, context loading, and output verification.
"""

import pytest
import time
from selenium.webdriver.common.by import By
from tests.e2e.helpers import SeleniumHelper


# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
#  AI Chat
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

class TestAIChatPage:
    """Test the AI Chat tool page."""

    def test_chat_page_loads(self, helper: SeleniumHelper, seeded_data):
        helper.go("/tools/chat")
        assert "AI Chat" in helper.title() or "Chat" in helper.title()
        assert not helper.has_text("Server Error")

    def test_chat_page_has_heading(self, helper: SeleniumHelper, seeded_data):
        helper.go("/tools/chat")
        assert helper.exists((By.XPATH, "//h1[contains(., 'AI Chat')]"))

    def test_chat_has_message_input(self, helper: SeleniumHelper, seeded_data):
        """Chat page should have a text input for messages."""
        helper.go("/tools/chat")
        source = helper.page_source()
        assert "x-model" in source or helper.exists(
            (By.CSS_SELECTOR, "input[type='text'], textarea")
        )

    def test_chat_has_send_button(self, helper: SeleniumHelper, seeded_data):
        """Chat page should have a send button."""
        helper.go("/tools/chat")
        source = helper.page_source()
        assert "send" in source.lower() or "Send" in source

    def test_chat_has_context_section(self, helper: SeleniumHelper, seeded_data):
        """Chat page should have a context loading section."""
        helper.go("/tools/chat")
        source = helper.page_source()
        assert "context" in source.lower() or "Context" in source

    def test_chat_has_lead_context_input(self, helper: SeleniumHelper, seeded_data):
        """Chat page should allow loading lead context."""
        helper.go("/tools/chat")
        source = helper.page_source()
        assert "lead" in source.lower() or "Lead ID" in source

    def test_chat_has_campaign_context_input(self, helper: SeleniumHelper, seeded_data):
        """Chat page should allow loading campaign context."""
        helper.go("/tools/chat")
        source = helper.page_source()
        assert "campaign" in source.lower() or "Campaign ID" in source

    def test_chat_has_system_prompt_field(self, helper: SeleniumHelper, seeded_data):
        """Chat page should have a system prompt field."""
        helper.go("/tools/chat")
        source = helper.page_source()
        assert "system" in source.lower() or "System Prompt" in source

    def test_chat_messages_area_exists(self, helper: SeleniumHelper, seeded_data):
        """Chat page should have a messages display area."""
        helper.go("/tools/chat")
        assert helper.exists((By.CSS_SELECTOR, "#chat-messages, [id*='chat'], [class*='chat']"))

    def test_chat_with_context_url_params(self, helper: SeleniumHelper, seeded_data):
        """Chat page should accept lead_id and campaign_id URL params."""
        helper.go("/tools/chat?lead_id=test123")
        assert not helper.has_text("Server Error")
        helper.go("/tools/chat?campaign_id=test456")
        assert not helper.has_text("Server Error")


# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
#  Jina Reader
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

class TestJinaReaderPage:
    """Test the Jina Reader tool page."""

    def test_jina_page_loads(self, helper: SeleniumHelper, seeded_data):
        helper.go("/tools/jina")
        assert "Jina" in helper.title()
        assert not helper.has_text("Server Error")

    def test_jina_page_has_heading(self, helper: SeleniumHelper, seeded_data):
        helper.go("/tools/jina")
        assert helper.exists((By.XPATH, "//h1[contains(., 'Jina')]"))

    def test_jina_has_url_input(self, helper: SeleniumHelper, seeded_data):
        """Jina page should have a URL input field."""
        helper.go("/tools/jina")
        assert helper.exists((By.CSS_SELECTOR, "input[type='url']"))

    def test_jina_has_fetch_button(self, helper: SeleniumHelper, seeded_data):
        """Jina page should have a Fetch button."""
        helper.go("/tools/jina")
        source = helper.page_source()
        assert "Fetch" in source

    def test_jina_has_copy_button_reference(self, helper: SeleniumHelper, seeded_data):
        """Jina page should have copy functionality in the output section."""
        helper.go("/tools/jina")
        source = helper.page_source()
        assert "copy" in source.lower() or "Copy" in source

    def test_jina_has_save_to_lead_reference(self, helper: SeleniumHelper, seeded_data):
        """Jina page should have Save to Lead functionality."""
        helper.go("/tools/jina")
        source = helper.page_source()
        assert "save" in source.lower() or "Save to Lead" in source

    def test_jina_url_input_is_required(self, helper: SeleniumHelper, seeded_data):
        """URL input should be required."""
        helper.go("/tools/jina")
        url_input = helper.find((By.CSS_SELECTOR, "input[type='url']"))
        assert url_input.get_attribute("required") is not None or url_input.get_attribute("required") == "true"

    def test_jina_output_area_exists(self, helper: SeleniumHelper, seeded_data):
        """Jina page should have a markdown output area (hidden initially)."""
        helper.go("/tools/jina")
        source = helper.page_source()
        assert "markdown" in source.lower() or "Markdown Output" in source


# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
#  LinkedIn Tester
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

class TestLinkedInTesterPage:
    """Test the LinkedIn Profile Tester page."""

    def test_linkedin_page_loads(self, helper: SeleniumHelper, seeded_data):
        helper.go("/tools/linkedin")
        assert "LinkedIn" in helper.title()
        assert not helper.has_text("Server Error")

    def test_linkedin_page_has_heading(self, helper: SeleniumHelper, seeded_data):
        helper.go("/tools/linkedin")
        assert helper.exists((By.XPATH, "//h1[contains(., 'LinkedIn')]"))

    def test_linkedin_has_url_input(self, helper: SeleniumHelper, seeded_data):
        """LinkedIn page should have a URL input field."""
        helper.go("/tools/linkedin")
        assert helper.exists((By.CSS_SELECTOR, "input[type='url']"))

    def test_linkedin_has_scrape_button(self, helper: SeleniumHelper, seeded_data):
        """LinkedIn page should have a Scrape button."""
        helper.go("/tools/linkedin")
        source = helper.page_source()
        assert "Scrape" in source

    def test_linkedin_has_profile_output_section(self, helper: SeleniumHelper, seeded_data):
        """LinkedIn page should have a profile output section (hidden initially)."""
        helper.go("/tools/linkedin")
        source = helper.page_source()
        assert "profile" in source.lower()

    def test_linkedin_has_save_to_lead(self, helper: SeleniumHelper, seeded_data):
        """LinkedIn page should have Save to Lead functionality."""
        helper.go("/tools/linkedin")
        source = helper.page_source()
        assert "save" in source.lower() or "Save" in source

    def test_linkedin_has_create_lead(self, helper: SeleniumHelper, seeded_data):
        """LinkedIn page should have Create Lead from profile functionality."""
        helper.go("/tools/linkedin")
        source = helper.page_source()
        assert "create" in source.lower() or "Create Lead" in source

    def test_linkedin_url_placeholder(self, helper: SeleniumHelper, seeded_data):
        """URL input should have a LinkedIn-specific placeholder."""
        helper.go("/tools/linkedin")
        url_input = helper.find((By.CSS_SELECTOR, "input[type='url']"))
        placeholder = url_input.get_attribute("placeholder") or ""
        assert "linkedin" in placeholder.lower()

    def test_linkedin_profile_card_structure(self, helper: SeleniumHelper, seeded_data):
        """LinkedIn page should have profile card structure in the output."""
        helper.go("/tools/linkedin")
        source = helper.page_source()
        # Check for profile data fields
        profile_fields = ["name", "headline", "location", "followers", "connections"]
        found = sum(1 for f in profile_fields if f in source.lower())
        assert found >= 3, f"LinkedIn output should reference profile fields, found {found}"

    def test_linkedin_experience_section(self, helper: SeleniumHelper, seeded_data):
        """LinkedIn page should have experience section in the output."""
        helper.go("/tools/linkedin")
        source = helper.page_source()
        assert "experience" in source.lower() or "Experience" in source

    def test_linkedin_raw_json_section(self, helper: SeleniumHelper, seeded_data):
        """LinkedIn page should have raw JSON section in the output."""
        helper.go("/tools/linkedin")
        source = helper.page_source()
        assert "json" in source.lower() or "JSON" in source or "Raw" in source

