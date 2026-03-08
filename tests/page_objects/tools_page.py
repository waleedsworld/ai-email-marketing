"""
Tools Page Objects — Chat, Jina Reader, LinkedIn Scraper.
"""

from selenium.webdriver.common.by import By
from tests.page_objects.base_page import BasePage


class ToolsChatPage(BasePage):
    """Page Object for the AI Chat tool page."""

    URL = "/tools/chat"

    # Locators
    PAGE_HEADING = (By.XPATH, "//h1[contains(text(), 'Chat') or contains(text(), 'AI')]")
    PROMPT_INPUT = (By.CSS_SELECTOR, "textarea[name='prompt'], input[name='prompt'], textarea[x-model*='prompt']")
    SYSTEM_PROMPT = (By.CSS_SELECTOR, "textarea[name='system_prompt'], input[name='system_prompt'], textarea[x-model*='system']")
    SEND_BTN = (By.CSS_SELECTOR, "button[type='submit'], button[contains(text(), 'Send')]")
    CHAT_MESSAGES = (By.CSS_SELECTOR, "[class*='message'], [class*='chat']")

    def open(self):
        self.navigate(self.URL)
        return self

    def is_loaded(self) -> bool:
        return self.exists(self.PAGE_HEADING)


class ToolsJinaPage(BasePage):
    """Page Object for the Jina Reader tool page."""

    URL = "/tools/jina"

    # Locators
    PAGE_HEADING = (By.XPATH, "//h1[contains(text(), 'Jina')]")
    URL_INPUT = (By.CSS_SELECTOR, "input[type='url'], input[x-model='url']")
    FETCH_BTN = (By.XPATH, "//button[contains(., 'Fetch')]")
    RESULT_AREA = (By.CSS_SELECTOR, "textarea[readonly], textarea[x-model='markdownContent']")

    def open(self):
        self.navigate(self.URL)
        return self

    def is_loaded(self) -> bool:
        return self.exists(self.PAGE_HEADING)


class ToolsLinkedInPage(BasePage):
    """Page Object for the LinkedIn Scraper tool page."""

    URL = "/tools/linkedin"

    # Locators
    PAGE_HEADING = (By.XPATH, "//h1[contains(text(), 'LinkedIn')]")
    URL_INPUT = (By.CSS_SELECTOR, "input[type='url'], input[x-model='linkedinUrl']")
    SCRAPE_BTN = (By.XPATH, "//button[contains(., 'Scrape')]")
    RESULT_AREA = (By.CSS_SELECTOR, "textarea[readonly]")

    def open(self):
        self.navigate(self.URL)
        return self

    def is_loaded(self) -> bool:
        return self.exists(self.PAGE_HEADING)

