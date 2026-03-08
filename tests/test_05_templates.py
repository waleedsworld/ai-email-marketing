"""
Test Suite 05 — Templates CRUD
================================
Verifies template creation, listing, and editing.
"""

import pytest
import time
from tests.page_objects.templates_page import TemplatesListPage, TemplateFormPage


class TestTemplatesList:
    """Test the Templates list page."""

    def test_templates_page_loads(self, driver, base_url):
        page = TemplatesListPage(driver, base_url).open()
        assert page.is_loaded(), "Templates page did not load"

    def test_templates_page_title(self, driver, base_url):
        page = TemplatesListPage(driver, base_url).open()
        assert "Template" in page.get_title()

    def test_new_template_button_exists(self, driver, base_url):
        page = TemplatesListPage(driver, base_url).open()
        assert page.exists(page.NEW_TEMPLATE_BTN), "New Template button should exist"


class TestTemplateCreation:
    """Test creating a new template."""

    def test_template_form_loads(self, driver, base_url):
        page = TemplateFormPage(driver, base_url).open_new()
        assert page.is_loaded(), "Template form did not load"

    def test_create_template(self, driver, base_url):
        form = TemplateFormPage(driver, base_url).open_new()
        form.fill_template(
            name="Welcome Email",
            subject="Welcome to {{company_name}}!",
            html_body="<h1>Hello {{first_name}}</h1><p>Welcome aboard!</p>",
        )
        form.submit()
        time.sleep(1)
        assert "/templates" in driver.current_url

    def test_created_template_appears(self, driver, base_url):
        page = TemplatesListPage(driver, base_url).open()
        source = page.get_page_source()
        assert "Welcome Email" in source, \
            "Created template should appear in the list"

