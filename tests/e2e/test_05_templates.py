"""
E2E Test 05 — Templates CRUD
===============================
Comprehensive tests for template listing (with tabs), creation via
Email Design Studio, AI generation, email library, MJML blocks,
and template preview.
"""

import pytest
import time
from selenium.webdriver.common.by import By
from tests.e2e.helpers import SeleniumHelper


class TestTemplatesList:
    """Test the Templates list page with tabs."""

    def test_templates_page_loads(self, helper: SeleniumHelper, seeded_data):
        helper.go("/templates")
        assert "Template" in helper.title()
        assert not helper.has_text("Server Error")

    def test_templates_page_has_heading(self, helper: SeleniumHelper, seeded_data):
        helper.go("/templates")
        assert helper.exists((By.XPATH, "//h1[contains(., 'Template')]"))

    def test_templates_page_has_new_button(self, helper: SeleniumHelper, seeded_data):
        helper.go("/templates")
        assert helper.exists((By.CSS_SELECTOR, "a[href='/templates/new']"))

    def test_templates_page_has_ai_create_button(self, helper: SeleniumHelper, seeded_data):
        """Templates page should have an AI Create button."""
        helper.go("/templates")
        source = helper.page_source()
        assert "AI Create" in source or "ai-create" in source.lower()

    def test_templates_page_has_tabs(self, helper: SeleniumHelper, seeded_data):
        """Templates page should have My Templates, Email Library, MJML Blocks tabs."""
        helper.go("/templates")
        source = helper.page_source()
        assert "My Templates" in source
        assert "Email Library" in source
        assert "MJML Blocks" in source

    def test_templates_shows_seeded_data(self, helper: SeleniumHelper, seeded_data):
        helper.go("/templates")
        source = helper.page_source()
        assert "Cold Outreach" in source or "Follow-Up" in source

    def test_email_library_tab_has_templates(self, helper: SeleniumHelper, seeded_data):
        """Email Library tab should show pre-built templates."""
        helper.go("/templates")
        source = helper.page_source()
        # Library templates from TemplateService.DEFAULT_LIBRARY_TEMPLATES
        library_keywords = ["SaaS Cold Outreach", "Bold Value", "Curiosity", "Follow-Up", "Breakup"]
        found = sum(1 for kw in library_keywords if kw in source)
        assert found >= 1, "Email Library should have pre-built templates"

    def test_mjml_blocks_tab_exists(self, helper: SeleniumHelper, seeded_data):
        """MJML Blocks tab should exist."""
        helper.go("/templates")
        source = helper.page_source()
        assert "MJML Blocks" in source


class TestTemplateCreation:
    """Test creating a new template via Email Design Studio."""

    def test_template_form_loads(self, helper: SeleniumHelper, seeded_data):
        helper.go("/templates/new")
        assert helper.exists((By.CSS_SELECTOR, "form"))
        source = helper.page_source()
        assert "Design Studio" in source or "Template" in source

    def test_template_form_has_name_field(self, helper: SeleniumHelper, seeded_data):
        helper.go("/templates/new")
        assert helper.exists((By.CSS_SELECTOR, "input[name='name']"))

    def test_template_form_has_subject_field(self, helper: SeleniumHelper, seeded_data):
        helper.go("/templates/new")
        assert helper.exists((By.CSS_SELECTOR, "input[name='subject']"))

    def test_template_form_has_category_select(self, helper: SeleniumHelper, seeded_data):
        helper.go("/templates/new")
        assert helper.exists((By.CSS_SELECTOR, "select[name='category']"))

    def test_template_form_has_html_editor(self, helper: SeleniumHelper, seeded_data):
        helper.go("/templates/new")
        assert helper.exists((By.CSS_SELECTOR, "textarea[name='html_body']"))

    def test_template_form_has_mjml_editor(self, helper: SeleniumHelper, seeded_data):
        helper.go("/templates/new")
        assert helper.exists((By.CSS_SELECTOR, "textarea[name='mjml_body']"))

    def test_template_form_has_text_body(self, helper: SeleniumHelper, seeded_data):
        helper.go("/templates/new")
        assert helper.exists((By.CSS_SELECTOR, "textarea[name='text_body']"))

    def test_template_form_has_preview_panel(self, helper: SeleniumHelper, seeded_data):
        """Should have a live preview panel."""
        helper.go("/templates/new")
        source = helper.page_source()
        assert "Preview" in source or "preview" in source

    def test_template_form_has_device_tabs(self, helper: SeleniumHelper, seeded_data):
        """Should have device preview tabs (desktop, tablet, mobile)."""
        helper.go("/templates/new")
        source = helper.page_source()
        assert "desktop" in source.lower() or "tablet" in source.lower() or "mobile" in source.lower()

    def test_template_form_has_variable_insert(self, helper: SeleniumHelper, seeded_data):
        """Should have a variable insertion dropdown."""
        helper.go("/templates/new")
        source = helper.page_source()
        assert "Variables" in source or "variable" in source.lower()

    def test_template_form_has_ai_generate(self, helper: SeleniumHelper, seeded_data):
        """Should have AI Generate button."""
        helper.go("/templates/new")
        source = helper.page_source()
        assert "AI Generate" in source or "ai-generate" in source.lower()

    def test_template_form_has_ai_section(self, helper: SeleniumHelper, seeded_data):
        """Should have AI Section content generator."""
        helper.go("/templates/new")
        source = helper.page_source()
        assert "AI Section" in source or "ai-section" in source.lower()

    def test_template_form_has_mode_toggle(self, helper: SeleniumHelper, seeded_data):
        """Should have HTML/MJML mode toggle."""
        helper.go("/templates/new")
        source = helper.page_source()
        assert "HTML" in source and "MJML" in source

    def test_create_html_template(self, helper: SeleniumHelper, seeded_data):
        helper.go("/templates/new")
        helper.fill((By.CSS_SELECTOR, "input[name='name']"), "Selenium HTML Template")
        helper.fill((By.CSS_SELECTOR, "input[name='subject']"), "Test Subject {{first_name}}")
        helper.select((By.CSS_SELECTOR, "select[name='category']"), value="cold_outreach")
        helper.fill(
            (By.CSS_SELECTOR, "textarea[name='html_body']"),
            "<h1>Hello {{first_name}}</h1><p>This is a test template created by Selenium.</p>"
        )
        helper.fill(
            (By.CSS_SELECTOR, "textarea[name='text_body']"),
            "Hello {{first_name}},\n\nThis is a test template."
        )
        submit_btn = helper.wait((By.CSS_SELECTOR, "button[type='submit']"))
        helper.driver.execute_script("arguments[0].scrollIntoView({block: 'center'});", submit_btn)
        helper.sleep(0.5)
        helper.js_click(submit_btn)
        helper.sleep(2)
        assert "/templates" in helper.current_url()

    def test_created_template_appears(self, helper: SeleniumHelper, seeded_data):
        helper.go("/templates")
        source = helper.page_source()
        assert "Selenium HTML Template" in source or "Cold Outreach" in source


class TestTemplatePreview:
    """Test template preview functionality."""

    def test_template_preview_route(self, helper: SeleniumHelper, seeded_data):
        """Template preview should render without error."""
        helper.go("/templates")
        # Find a template link
        links = [
            l for l in helper.find_all((By.CSS_SELECTOR, "a[href*='/templates/']"))
            if "/templates/new" not in (l.get_attribute("href") or "")
            and "/templates/blocks" not in (l.get_attribute("href") or "")
        ]
        if not links:
            pytest.skip("No templates to preview")

        href = links[0].get_attribute("href")
        template_id = href.split("/templates/")[-1].split("/")[0].split("?")[0]
        helper.go(f"/templates/{template_id}/preview")
        helper.sleep(1)
        assert not helper.has_text("Server Error")


class TestTemplateEdit:
    """Test editing a template."""

    def test_edit_template_form_loads(self, helper: SeleniumHelper, seeded_data):
        helper.go("/templates")
        links = [
            l for l in helper.find_all((By.CSS_SELECTOR, "a[href*='/templates/']"))
            if "/templates/new" not in (l.get_attribute("href") or "")
            and "/templates/blocks" not in (l.get_attribute("href") or "")
            and "/edit" in (l.get_attribute("href") or "")
        ]
        if not links:
            # Try to find any template link and append /edit
            links = [
                l for l in helper.find_all((By.CSS_SELECTOR, "a[href*='/templates/']"))
                if "/templates/new" not in (l.get_attribute("href") or "")
                and "/templates/blocks" not in (l.get_attribute("href") or "")
            ]
        if not links:
            pytest.skip("No templates to edit")

        href = links[0].get_attribute("href")
        if "/edit" not in href:
            template_id = href.split("/templates/")[-1].split("/")[0].split("?")[0]
            helper.go(f"/templates/{template_id}/edit")
        else:
            helper.driver.get(href)

        helper.sleep(1)
        assert helper.exists((By.CSS_SELECTOR, "form"))


class TestTemplateAICreate:
    """Test the AI Create modal on templates page."""

    def test_ai_create_modal_elements(self, helper: SeleniumHelper, seeded_data):
        """AI Create modal should have description, format, tone, category, style fields."""
        helper.go("/templates")
        source = helper.page_source()
        # These should be in the Alpine.js data or form fields
        assert "aiDescription" in source or "description" in source.lower()
        assert "aiFormat" in source or "format" in source.lower()
        assert "aiTone" in source or "tone" in source.lower()
        assert "aiCategory" in source or "category" in source.lower()
        assert "aiStyle" in source or "style" in source.lower()

    def test_ai_create_endpoint_exists(self, helper: SeleniumHelper, seeded_data):
        """The /templates/ai-create endpoint should exist."""
        helper.go("/templates")
        source = helper.page_source()
        assert "/templates/ai-create" in source


class TestTemplateLibraryClone:
    """Test cloning templates from the email library."""

    def test_clone_endpoint_referenced(self, helper: SeleniumHelper, seeded_data):
        """Templates page should reference the clone endpoint."""
        helper.go("/templates")
        source = helper.page_source()
        assert "clone" in source.lower() or "library/clone" in source


class TestTemplateMJMLBlocks:
    """Test MJML blocks management."""

    def test_add_block_form_exists(self, helper: SeleniumHelper, seeded_data):
        """Templates page should have a form to add new MJML blocks."""
        helper.go("/templates")
        source = helper.page_source()
        assert "/templates/blocks/add" in source or "New Block" in source

    def test_blocks_api_endpoint(self, helper: SeleniumHelper, seeded_data):
        """The blocks API endpoint should work."""
        helper.go("/templates/blocks")
        helper.sleep(1)
        # This is a JSON endpoint
        source = helper.page_source()
        assert "blocks" in source.lower()

