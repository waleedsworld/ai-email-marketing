"""
Base Page Object — shared helpers for all page objects.
"""

from selenium.webdriver.remote.webdriver import WebDriver
from selenium.webdriver.remote.webelement import WebElement
from selenium.webdriver.common.by import By
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
from selenium.common.exceptions import TimeoutException, NoSuchElementException


class BasePage:
    """Base class for all Page Objects."""

    TIMEOUT = 10

    def __init__(self, driver: WebDriver, base_url: str):
        self.driver = driver
        self.base_url = base_url

    # ── Navigation ──

    def navigate(self, path: str = "/"):
        """Navigate to a path relative to base_url."""
        self.driver.get(f"{self.base_url}{path}")
        return self

    def current_url(self) -> str:
        return self.driver.current_url

    def current_path(self) -> str:
        """Return just the path portion of the current URL."""
        from urllib.parse import urlparse
        return urlparse(self.driver.current_url).path

    # ── Waits ──

    def wait_for(self, locator: tuple, timeout: int = None) -> WebElement:
        """Wait for an element to be present and return it."""
        timeout = timeout or self.TIMEOUT
        return WebDriverWait(self.driver, timeout).until(
            EC.presence_of_element_located(locator)
        )

    def wait_for_visible(self, locator: tuple, timeout: int = None) -> WebElement:
        """Wait for an element to be visible and return it."""
        timeout = timeout or self.TIMEOUT
        return WebDriverWait(self.driver, timeout).until(
            EC.visibility_of_element_located(locator)
        )

    def wait_for_clickable(self, locator: tuple, timeout: int = None) -> WebElement:
        """Wait for an element to be clickable and return it."""
        timeout = timeout or self.TIMEOUT
        return WebDriverWait(self.driver, timeout).until(
            EC.element_to_be_clickable(locator)
        )

    def wait_for_url_contains(self, text: str, timeout: int = None):
        """Wait until the URL contains the given text."""
        timeout = timeout or self.TIMEOUT
        WebDriverWait(self.driver, timeout).until(
            EC.url_contains(text)
        )

    def wait_for_text(self, locator: tuple, text: str, timeout: int = None):
        """Wait for an element to contain specific text."""
        timeout = timeout or self.TIMEOUT
        WebDriverWait(self.driver, timeout).until(
            EC.text_to_be_present_in_element(locator, text)
        )

    # ── Finders ──

    def find(self, locator: tuple) -> WebElement:
        return self.driver.find_element(*locator)

    def find_all(self, locator: tuple) -> list[WebElement]:
        return self.driver.find_elements(*locator)

    def exists(self, locator: tuple) -> bool:
        """Check if an element exists on the page."""
        try:
            self.driver.find_element(*locator)
            return True
        except NoSuchElementException:
            return False

    # ── Actions ──

    def click(self, locator: tuple):
        """Click an element."""
        self.wait_for_clickable(locator).click()

    def type_text(self, locator: tuple, text: str, clear: bool = True):
        """Type text into an input field."""
        element = self.wait_for_visible(locator)
        if clear:
            element.clear()
        element.send_keys(text)

    def select_option(self, locator: tuple, value: str):
        """Select an option from a <select> element by value."""
        from selenium.webdriver.support.ui import Select
        element = self.wait_for_visible(locator)
        Select(element).select_by_value(value)

    def get_text(self, locator: tuple) -> str:
        """Get the text content of an element."""
        return self.wait_for(locator).text

    def get_value(self, locator: tuple) -> str:
        """Get the value attribute of an input element."""
        return self.wait_for(locator).get_attribute("value") or ""

    def submit_form(self, locator: tuple):
        """Submit a form by clicking the submit button."""
        self.click(locator)

    # ── Page state ──

    def get_title(self) -> str:
        return self.driver.title

    def get_page_source(self) -> str:
        return self.driver.page_source

    def has_text(self, text: str) -> bool:
        """Check if text appears anywhere on the page."""
        return text in self.driver.page_source

    def take_screenshot(self, name: str):
        """Take a screenshot and save it."""
        import os
        screenshots_dir = os.path.join(
            os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
            "screenshots"
        )
        os.makedirs(screenshots_dir, exist_ok=True)
        self.driver.save_screenshot(os.path.join(screenshots_dir, f"{name}.png"))

    # ── Flash messages ──

    def get_flash_messages(self) -> list[str]:
        """Get all flash message texts on the page (if rendered)."""
        try:
            elements = self.find_all((By.CSS_SELECTOR, ".flash-message, [role='alert']"))
            return [el.text for el in elements]
        except Exception:
            return []

