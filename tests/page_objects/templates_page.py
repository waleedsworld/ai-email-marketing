"""
Templates Page Object — covers list and form views.
"""

from selenium.webdriver.common.by import By
from tests.page_objects.base_page import BasePage


class TemplatesListPage(BasePage):
    """Page Object for the Templates list page."""

    URL = "/templates"

    # Locators
    PAGE_HEADING = (By.XPATH, "//h1[contains(text(), 'Template')]")
    TEMPLATES_TABLE = (By.CSS_SELECTOR, "table")
    TABLE_ROWS = (By.CSS_SELECTOR, "table tbody tr")
    NEW_TEMPLATE_BTN = (By.CSS_SELECTOR, "a[href='/templates/new']")
    EMPTY_STATE = (By.XPATH, "//*[contains(text(), 'No template')]")

    def open(self):
        self.navigate(self.URL)
        return self

    def is_loaded(self) -> bool:
        return self.exists(self.PAGE_HEADING)

    def get_row_count(self) -> int:
        rows = self.find_all(self.TABLE_ROWS)
        return len([r for r in rows if "No template" not in r.text])

    def click_new_template(self):
        self.click(self.NEW_TEMPLATE_BTN)

    def has_empty_state(self) -> bool:
        return self.exists(self.EMPTY_STATE)


class TemplateFormPage(BasePage):
    """Page Object for the Template add/edit form."""

    URL_NEW = "/templates/new"

    # Locators
    NAME_INPUT = (By.CSS_SELECTOR, "input[name='name']")
    CATEGORY_INPUT = (By.CSS_SELECTOR, "select[name='category'], input[name='category']")
    SUBJECT_INPUT = (By.CSS_SELECTOR, "input[name='subject']")
    HTML_BODY = (By.CSS_SELECTOR, "textarea[name='html_body']")
    PLAIN_BODY = (By.CSS_SELECTOR, "textarea[name='plain_body']")
    SUBMIT_BTN = (By.CSS_SELECTOR, "button[type='submit']")
    FORM = (By.CSS_SELECTOR, "form")

    def open_new(self):
        self.navigate(self.URL_NEW)
        return self

    def fill_template(self, name: str = "", subject: str = "",
                      html_body: str = "", category: str = ""):
        if name:
            self.type_text(self.NAME_INPUT, name)
        if subject:
            self.type_text(self.SUBJECT_INPUT, subject)
        if html_body and self.exists(self.HTML_BODY):
            self.type_text(self.HTML_BODY, html_body)
        if category and self.exists(self.CATEGORY_INPUT):
            try:
                self.select_option(self.CATEGORY_INPUT, category)
            except Exception:
                self.type_text(self.CATEGORY_INPUT, category)

    def submit(self):
        self.click(self.SUBMIT_BTN)

    def is_loaded(self) -> bool:
        return self.exists(self.FORM)

