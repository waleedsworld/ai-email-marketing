"""
E2E Test Suite — Shared Fixtures
==================================
Starts the Flask app in a background thread, provides a Selenium WebDriver,
seeds test data, captures screenshots on failure, and optionally records
a video of the entire test run with bounding-box highlights.
"""

import os
import sys
import time
import threading
import shutil
import json
import pytest

# Ensure project root is on path
PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, PROJECT_ROOT)

from selenium import webdriver
from selenium.webdriver.chrome.options import Options as ChromeOptions

from tests.e2e.helpers import SeleniumHelper, set_recorder, get_recorder
from tests.e2e.setup import TestDataSeeder

BASE_URL = "http://127.0.0.1:5098"
SCREENSHOTS_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "screenshots")

# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
#  Test Phase Definitions (for title cards)
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
TEST_PHASES = {
    "test_01_navigation": ("Phase 1: Navigation", "Verifying all pages load and sidebar works"),
    "test_02_dashboard": ("Phase 2: Dashboard", "KPI cards, recent activity, quick actions"),
    "test_03_leads": ("Phase 3: Leads", "CRUD operations, search, detail pages"),
    "test_04_campaigns": ("Phase 4: Campaigns", "Campaign creation, editing, status management"),
    "test_05_templates": ("Phase 5: Templates", "Template CRUD, tabs, library, blocks"),
    "test_06_drafts_outbox": ("Phase 6: Drafts & Outbox", "Draft management and email sending"),
    "test_07_tools": ("Phase 7: Tools", "AI Chat, Jina Reader, LinkedIn Tester"),
    "test_08_assets": ("Phase 8: Asset Library", "Upload, filter, copy, delete assets"),
    "test_09_businesses": ("Phase 9: Businesses", "Multi-business CRUD and switcher"),
    "test_10_settings": ("Phase 10: Settings", "App settings and AI configuration"),
    "test_11_ai_features": ("Phase 11: AI Features", "AI templates, scoring, enrichment, filters"),
}

# Track which phases have had their title card inserted
_inserted_phases = set()


@pytest.fixture(scope="session")
def flask_server():
    """Start the Flask app on a test port in a daemon thread."""
    test_data_dir = os.path.join(PROJECT_ROOT, "data_e2e_test")
    os.makedirs(test_data_dir, exist_ok=True)

    # Patch settings path before importing app
    import app as flask_app_module
    flask_app_module.DATA_DIR = test_data_dir
    flask_app_module.SETTINGS_PATH = os.path.join(test_data_dir, "settings.json")

    # Initialize test settings
    flask_app_module._save_settings({
        "mock_email": True,
        "ai_features": True,
        "ai_email_writing": True,
        "ai_draft_review": True,
        "ai_lead_scoring": True,
        "ai_send_time_optimizer": True,
        "auto_linkedin_scrape": False,
        "auto_website_fetch": False,
        "auto_enrich_on_view": False,
        "send_throttle_seconds": 0,
        "ai_temperature": 0.7,
        "ai_max_tokens": 2000,
        "default_sender_name": "E2E Test Sender",
        "default_sender_email": "test@e2etest.com",
        "ai_system_prompt": "You are a helpful test assistant.",
        "ai_email_system_prompt": "You are an expert email writer for testing.",
    })

    app = flask_app_module.app
    app.config["TESTING"] = True
    app.config["WTF_CSRF_ENABLED"] = False

    server_thread = threading.Thread(
        target=lambda: app.run(host="127.0.0.1", port=5098, debug=False, use_reloader=False),
        daemon=True,
    )
    server_thread.start()

    # Wait for server to be ready
    import urllib.request
    for _ in range(40):
        try:
            urllib.request.urlopen(BASE_URL + "/")
            break
        except Exception:
            time.sleep(0.3)
    else:
        pytest.fail("Flask server did not start in time")

    yield BASE_URL

    # Cleanup test data
    if os.path.exists(test_data_dir):
        shutil.rmtree(test_data_dir, ignore_errors=True)


@pytest.fixture(scope="session")
def driver(flask_server):
    """Create a Chrome WebDriver for the test session (headless by default)."""
    options = ChromeOptions()

    # Check if headed mode is requested
    headed = os.environ.get("E2E_HEADED") == "1"
    if not headed:
        options.add_argument("--headless=new")

    options.add_argument("--no-sandbox")
    options.add_argument("--disable-dev-shm-usage")
    options.add_argument("--disable-gpu")
    options.add_argument("--disable-extensions")
    options.add_argument("--disable-infobars")
    options.add_argument("--disable-web-security")
    options.add_argument("--allow-running-insecure-content")

    # Window size — use recording size if recording, otherwise default
    window_size = os.environ.get("E2E_WINDOW_SIZE", "1440x900")
    w, h = window_size.split("x")
    options.add_argument(f"--window-size={w},{h}")

    try:
        from webdriver_manager.chrome import ChromeDriverManager
        from selenium.webdriver.chrome.service import Service as ChromeService
        service = ChromeService(ChromeDriverManager().install())
        browser = webdriver.Chrome(service=service, options=options)
    except Exception:
        browser = webdriver.Chrome(options=options)

    browser.implicitly_wait(5)
    browser.set_page_load_timeout(30)

    # ── Video Recording Setup ──
    recording = os.environ.get("E2E_RECORD") == "1"
    recorder = None
    if recording:
        from tests.e2e.recorder import VideoRecorder
        fps = int(os.environ.get("E2E_FPS", "4"))
        recorder = VideoRecorder(browser, fps=fps, window_size=(int(w), int(h)))
        set_recorder(recorder)

        # Intro title card (before recording starts — added directly to buffer)
        from datetime import datetime
        recorder.title_card(
            "AI Based Email Marketing — E2E Test Suite",
            datetime.now().strftime("%B %d, %Y at %H:%M"),
            duration=8,
        )
        recorder.start()

    yield browser

    # ── Video Recording Teardown ──
    if recorder:
        recorder.stop()

        # Results summary title card
        passed = int(os.environ.get("E2E_PASSED", "0"))
        failed = int(os.environ.get("E2E_FAILED", "0"))
        skipped = int(os.environ.get("E2E_SKIPPED", "0"))
        icon = "✅" if failed == 0 else "❌"
        recorder.title_card(
            f"{icon} Test Results",
            f"{passed} passed, {failed} failed, {skipped} skipped",
            duration=8,
        )

        video_path = recorder.compile()
        if video_path:
            os.environ["E2E_VIDEO_PATH"] = video_path

    browser.quit()


@pytest.fixture(scope="session")
def base_url(flask_server):
    """Return the base URL of the running Flask server."""
    return flask_server


@pytest.fixture(scope="session")
def helper(driver, base_url):
    """Create a SeleniumHelper instance for the test session."""
    return SeleniumHelper(driver, base_url)


@pytest.fixture(scope="session")
def seeded_data(flask_server):
    """Seed test data before any tests run."""
    seeder = TestDataSeeder(flask_server)
    seeder.seed_all()
    verification = seeder.verify_data()
    # Print verification results for debugging
    for key, val in verification.items():
        print(f"  Seed verify: {key} = {val}")
    return seeder


@pytest.fixture(autouse=True)
def screenshot_on_failure(request, driver):
    """Take a screenshot if a test fails."""
    yield
    if hasattr(request.node, "rep_call") and request.node.rep_call.failed:
        os.makedirs(SCREENSHOTS_DIR, exist_ok=True)
        name = request.node.name.replace("/", "_").replace("::", "_")[:80]
        path = os.path.join(SCREENSHOTS_DIR, f"FAIL_{name}.png")
        try:
            driver.save_screenshot(path)
        except Exception:
            pass


@pytest.fixture(autouse=True)
def insert_phase_title_card(request):
    """Automatically insert a title card when entering a new test phase (module)."""
    rec = get_recorder()
    if not rec:
        yield
        return

    # Extract the module name from the test node
    module_name = request.node.module.__name__.split(".")[-1]  # e.g. "test_03_leads"

    if module_name not in _inserted_phases and module_name in TEST_PHASES:
        _inserted_phases.add(module_name)
        title, subtitle = TEST_PHASES[module_name]

        # Briefly pause recording to insert the title card cleanly
        was_recording = rec.recording
        if was_recording:
            rec.stop()

        rec.title_card(title, subtitle, duration=5)

        if was_recording:
            rec.start()

    yield


@pytest.hookimpl(tryfirst=True, hookwrapper=True)
def pytest_runtest_makereport(item, call):
    """Attach test result to the request node for screenshot fixture."""
    outcome = yield
    rep = outcome.get_result()
    setattr(item, f"rep_{rep.when}", rep)

    # Track pass/fail/skip counts for the results title card
    if rep.when == "call":
        if rep.passed:
            os.environ["E2E_PASSED"] = str(int(os.environ.get("E2E_PASSED", "0")) + 1)
        elif rep.failed:
            os.environ["E2E_FAILED"] = str(int(os.environ.get("E2E_FAILED", "0")) + 1)
        elif rep.skipped:
            os.environ["E2E_SKIPPED"] = str(int(os.environ.get("E2E_SKIPPED", "0")) + 1)
    elif rep.when == "setup" and rep.skipped:
        os.environ["E2E_SKIPPED"] = str(int(os.environ.get("E2E_SKIPPED", "0")) + 1)
