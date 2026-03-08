"""
Campaigns Page Object — covers list, form, and detail views.
"""

from selenium.webdriver.common.by import By
from tests.page_objects.base_page import BasePage


class CampaignsListPage(BasePage):
    """Page Object for the Campaigns list page."""

    URL = "/campaigns"

    # Locators
    PAGE_HEADING = (By.XPATH, "//h1[contains(text(), 'Campaign')]")
    CAMPAIGNS_TABLE = (By.CSS_SELECTOR, "table")
    TABLE_ROWS = (By.CSS_SELECTOR, "table tbody tr")
    NEW_CAMPAIGN_BTN = (By.CSS_SELECTOR, "a[href='/campaigns/new']")
    EMPTY_STATE = (By.XPATH, "//*[contains(text(), 'No campaign')]")

    def open(self):
        self.navigate(self.URL)
        return self

    def is_loaded(self) -> bool:
        return self.exists(self.PAGE_HEADING)

    def get_row_count(self) -> int:
        rows = self.find_all(self.TABLE_ROWS)
        return len([r for r in rows if "No campaign" not in r.text])

    def click_new_campaign(self):
        self.click(self.NEW_CAMPAIGN_BTN)

    def has_empty_state(self) -> bool:
        return self.exists(self.EMPTY_STATE)

    def click_campaign_link(self, name: str):
        link = (By.XPATH, f"//a[contains(text(), '{name}')]")
        self.click(link)


class CampaignFormPage(BasePage):
    """Page Object for the Campaign add/edit form."""

    URL_NEW = "/campaigns/new"

    # Locators
    NAME_INPUT = (By.CSS_SELECTOR, "input[name='name']")
    DESCRIPTION_INPUT = (By.CSS_SELECTOR, "textarea[name='description'], input[name='description']")
    SENDER_NAME = (By.CSS_SELECTOR, "input[name='sender_name']")
    SENDER_EMAIL = (By.CSS_SELECTOR, "input[name='sender_email']")
    SUBMIT_BTN = (By.CSS_SELECTOR, "button[type='submit']")
    FORM = (By.CSS_SELECTOR, "form")

    def open_new(self):
        self.navigate(self.URL_NEW)
        return self

    def fill_campaign(self, name: str = "", description: str = "",
                      sender_name: str = "", sender_email: str = ""):
        if name:
            self.type_text(self.NAME_INPUT, name)
        if description and self.exists(self.DESCRIPTION_INPUT):
            self.type_text(self.DESCRIPTION_INPUT, description)
        if sender_name and self.exists(self.SENDER_NAME):
            self.type_text(self.SENDER_NAME, sender_name)
        if sender_email and self.exists(self.SENDER_EMAIL):
            self.type_text(self.SENDER_EMAIL, sender_email)

    def submit(self):
        self.click(self.SUBMIT_BTN)

    def is_loaded(self) -> bool:
        return self.exists(self.FORM)


class CampaignDetailPage(BasePage):
    """Page Object for the Campaign detail page."""

    # Locators
    CAMPAIGN_NAME = (By.CSS_SELECTOR, "h1, h2")
    STEPS_TAB = (By.XPATH, "//a[contains(@href, 'tab=steps')] | //button[contains(text(), 'Step')]")
    LEADS_TAB = (By.XPATH, "//a[contains(@href, 'tab=leads')] | //button[contains(text(), 'Lead')]")
    ADD_STEP_FORM = (By.CSS_SELECTOR, "form[action*='steps/add']")
    DELETE_BTN = (By.CSS_SELECTOR, "form[action*='/delete'] button")

    def open(self, campaign_id: str):
        self.navigate(f"/campaigns/{campaign_id}")
        return self

    def is_loaded(self) -> bool:
        return self.exists(self.CAMPAIGN_NAME)

    def get_campaign_name(self) -> str:
        return self.get_text(self.CAMPAIGN_NAME)

