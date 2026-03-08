"""
Settings Page Object
"""

from selenium.webdriver.common.by import By
from tests.page_objects.base_page import BasePage


class SettingsPage(BasePage):
    """Page Object for the Settings page."""

    URL = "/settings"

    # Locators
    PAGE_HEADING = (By.XPATH, "//h1[contains(text(), 'Settings')]")
    FORM = (By.CSS_SELECTOR, "form[action='/settings']")
    SENDER_NAME = (By.CSS_SELECTOR, "input[name='default_sender_name']")
    SENDER_EMAIL = (By.CSS_SELECTOR, "input[name='default_sender_email']")
    THROTTLE_INPUT = (By.CSS_SELECTOR, "input[name='send_throttle_seconds']")
    MOCK_EMAIL_TOGGLE = (By.CSS_SELECTOR, "input[name='mock_email']")
    AI_FEATURES_TOGGLE = (By.CSS_SELECTOR, "input[name='ai_features']")
    AI_EMAIL_TOGGLE = (By.CSS_SELECTOR, "input[name='ai_email_writing']")
    AUTO_LINKEDIN_TOGGLE = (By.CSS_SELECTOR, "input[name='auto_linkedin_scrape']")
    AUTO_WEBSITE_TOGGLE = (By.CSS_SELECTOR, "input[name='auto_website_fetch']")
    SAVE_BTN = (By.CSS_SELECTOR, "button[type='submit']")
    CLEAR_DATA_BTN = (By.CSS_SELECTOR, "form[action='/settings/clear-data'] button")
    DANGER_ZONE = (By.XPATH, "//*[contains(., 'Danger Zone')]")

    def open(self):
        self.navigate(self.URL)
        return self

    def is_loaded(self) -> bool:
        return self.exists(self.PAGE_HEADING)

    def get_sender_name(self) -> str:
        return self.get_value(self.SENDER_NAME)

    def get_sender_email(self) -> str:
        return self.get_value(self.SENDER_EMAIL)

    def set_sender_name(self, name: str):
        self.type_text(self.SENDER_NAME, name)

    def set_sender_email(self, email: str):
        self.type_text(self.SENDER_EMAIL, email)

    def save_settings(self):
        self.click(self.SAVE_BTN)

    def has_danger_zone(self) -> bool:
        return self.exists(self.DANGER_ZONE)

