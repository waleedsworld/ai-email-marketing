"""
Leads Page Object — covers list, form, and detail views.
"""

from selenium.webdriver.common.by import By
from tests.page_objects.base_page import BasePage


class LeadsListPage(BasePage):
    """Page Object for the Leads list page."""

    URL = "/leads"

    # Locators
    PAGE_HEADING = (By.XPATH, "//h1[contains(text(), 'Leads')]")
    LEADS_TABLE = (By.CSS_SELECTOR, "table")
    TABLE_ROWS = (By.CSS_SELECTOR, "table tbody tr")
    NEW_LEAD_BTN = (By.CSS_SELECTOR, "a[href='/leads/new']")
    SEARCH_INPUT = (By.CSS_SELECTOR, "input[name='q'], input[placeholder*='Search']")
    STATUS_FILTER = (By.CSS_SELECTOR, "select[name='status']")
    EXPORT_BTN = (By.CSS_SELECTOR, "a[href='/leads/export']")
    IMPORT_FORM = (By.CSS_SELECTOR, "form[action='/leads/import']")
    FETCH_BTN = (By.XPATH, "//button[contains(text(), 'Fetch') or contains(text(), 'Apify')]")
    EMPTY_STATE = (By.XPATH, "//*[contains(text(), 'No leads')]")
    SELECT_ALL_CHECKBOX = (By.CSS_SELECTOR, "#select-all")
    BULK_DELETE_BTN = (By.CSS_SELECTOR, "form[action='/leads/delete'] button[type='submit']")

    def open(self):
        self.navigate(self.URL)
        return self

    def is_loaded(self) -> bool:
        return self.exists(self.PAGE_HEADING)

    def get_table_rows(self) -> list:
        return self.find_all(self.TABLE_ROWS)

    def get_row_count(self) -> int:
        rows = self.get_table_rows()
        # Filter out empty-state rows
        return len([r for r in rows if "No leads" not in r.text])

    def click_new_lead(self):
        self.click(self.NEW_LEAD_BTN)

    def search_leads(self, query: str):
        self.type_text(self.SEARCH_INPUT, query)

    def has_empty_state(self) -> bool:
        return self.exists(self.EMPTY_STATE)

    def click_lead_link(self, name: str):
        link = (By.XPATH, f"//a[contains(text(), '{name}')]")
        self.click(link)


class LeadFormPage(BasePage):
    """Page Object for the Lead add/edit form."""

    URL_NEW = "/leads/new"

    # Locators
    FIRST_NAME = (By.CSS_SELECTOR, "input[name='first_name']")
    LAST_NAME = (By.CSS_SELECTOR, "input[name='last_name']")
    FULL_NAME = (By.CSS_SELECTOR, "input[name='full_name']")
    EMAIL = (By.CSS_SELECTOR, "input[name='email']")
    POSITION = (By.CSS_SELECTOR, "input[name='position']")
    ORG_NAME = (By.CSS_SELECTOR, "input[name='org_name']")
    COUNTRY = (By.CSS_SELECTOR, "input[name='country']")
    LINKEDIN_URL = (By.CSS_SELECTOR, "input[name='linkedin_url']")
    WEBSITE = (By.CSS_SELECTOR, "input[name='website']")
    SUBMIT_BTN = (By.CSS_SELECTOR, "button[type='submit']")
    FORM = (By.CSS_SELECTOR, "form")

    def open_new(self):
        self.navigate(self.URL_NEW)
        return self

    def open_edit(self, lead_id: str):
        self.navigate(f"/leads/{lead_id}/edit")
        return self

    def fill_lead(self, first_name: str = "", last_name: str = "",
                  email: str = "", position: str = "", org_name: str = "",
                  country: str = "", full_name: str = ""):
        if full_name and self.exists(self.FULL_NAME):
            self.type_text(self.FULL_NAME, full_name)
        if first_name and self.exists(self.FIRST_NAME):
            self.type_text(self.FIRST_NAME, first_name)
        if last_name and self.exists(self.LAST_NAME):
            self.type_text(self.LAST_NAME, last_name)
        if email and self.exists(self.EMAIL):
            self.type_text(self.EMAIL, email)
        if position and self.exists(self.POSITION):
            self.type_text(self.POSITION, position)
        if org_name and self.exists(self.ORG_NAME):
            self.type_text(self.ORG_NAME, org_name)
        if country and self.exists(self.COUNTRY):
            self.type_text(self.COUNTRY, country)

    def submit(self):
        self.click(self.SUBMIT_BTN)

    def is_loaded(self) -> bool:
        return self.exists(self.FORM)


class LeadDetailPage(BasePage):
    """Page Object for the Lead detail page."""

    # Locators
    LEAD_NAME = (By.CSS_SELECTOR, "h1, h2")
    LEAD_EMAIL = (By.XPATH, "//*[contains(text(), '@')]")
    BLOCKS_TAB = (By.XPATH, "//a[contains(@href, 'tab=blocks')] | //button[contains(text(), 'Block')]")
    ADD_BLOCK_FORM = (By.CSS_SELECTOR, "form[action*='blocks/add']")
    BLOCK_CONTENT = (By.CSS_SELECTOR, "textarea[name='content']")
    BLOCK_TITLE = (By.CSS_SELECTOR, "input[name='title']")
    ENRICH_LINKEDIN_BTN = (By.CSS_SELECTOR, "form[action*='enrich/linkedin'] button")
    ENRICH_WEBSITE_BTN = (By.CSS_SELECTOR, "form[action*='enrich/website'] button")
    ENRICH_AI_BTN = (By.CSS_SELECTOR, "form[action*='enrich/ai'] button")

    def open(self, lead_id: str):
        self.navigate(f"/leads/{lead_id}")
        return self

    def is_loaded(self) -> bool:
        return self.exists(self.LEAD_NAME)

    def get_lead_name(self) -> str:
        return self.get_text(self.LEAD_NAME)

