#!/usr/bin/env python3
"""
E2E Test Runner — Orchestrates the full test suite with video recording.
=========================================================================
Usage:
    python -m tests.e2e.runner                        # Run all tests
    python -m tests.e2e.runner --record               # Record video
    python -m tests.e2e.runner --record --headed      # Record with visible browser
    python -m tests.e2e.runner --record --fps 6       # Higher FPS recording
    python -m tests.e2e.runner --module test_03       # Run specific module
    python -m tests.e2e.runner --verbose              # Verbose output
    python -m tests.e2e.runner --headed               # Run with visible browser
"""

import sys
import os
import time
import argparse
from datetime import datetime

PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
TESTS_DIR = os.path.dirname(os.path.abspath(__file__))

# Ensure project root is on path
sys.path.insert(0, PROJECT_ROOT)


def parse_args():
    parser = argparse.ArgumentParser(description="E2E Test Runner for AI Based Email Marketing")
    parser.add_argument("--module", "-m", help="Run specific test module (e.g. test_03_leads)")
    parser.add_argument("--verbose", "-v", action="store_true", help="Verbose output")
    parser.add_argument("--headed", action="store_true", help="Run with visible browser (not headless)")
    parser.add_argument("--failfast", "-x", action="store_true", help="Stop on first failure")
    parser.add_argument("--html-report", action="store_true", help="Generate HTML report (requires pytest-html)")
    parser.add_argument("--parallel", "-p", action="store_true", help="Run tests in parallel (requires pytest-xdist)")
    # Video recording options
    parser.add_argument("--record", action="store_true", help="Record video of the test run")
    parser.add_argument("--fps", type=int, default=4, help="Recording FPS (default: 4)")
    parser.add_argument("--window-size", default="1440x900", help="Browser window size (default: 1440x900)")
    return parser.parse_args()


def build_pytest_args(args):
    """Build the pytest command-line arguments."""
    pytest_args = []

    # Test target
    if args.module:
        target = os.path.join(TESTS_DIR, f"{args.module}.py")
        if not os.path.exists(target):
            # Try with prefix
            for f in os.listdir(TESTS_DIR):
                if f.startswith(args.module) and f.endswith(".py"):
                    target = os.path.join(TESTS_DIR, f)
                    break
        pytest_args.append(target)
    else:
        pytest_args.append(TESTS_DIR)

    # Verbosity
    if args.verbose:
        pytest_args.extend(["-v", "--tb=long"])
    else:
        pytest_args.extend(["-v", "--tb=short"])

    # Fail fast
    if args.failfast:
        pytest_args.append("-x")

    # HTML report
    if args.html_report:
        report_path = os.path.join(PROJECT_ROOT, "tests", "report.html")
        pytest_args.extend([f"--html={report_path}", "--self-contained-html"])

    # Parallel
    if args.parallel:
        pytest_args.extend(["-n", "auto"])

    # Headed mode (set env var for conftest to pick up)
    if args.headed:
        os.environ["E2E_HEADED"] = "1"

    # Recording mode (set env var for conftest to pick up)
    if args.record:
        os.environ["E2E_RECORD"] = "1"
        os.environ["E2E_FPS"] = str(args.fps)
        os.environ["E2E_WINDOW_SIZE"] = args.window_size

    # Always show print output
    pytest_args.append("-s")

    # Ordering
    pytest_args.append("--import-mode=importlib")

    return pytest_args


# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
#  Test Phase Definitions (for title cards)
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
TEST_PHASES = [
    ("test_01_navigation", "Phase 1: Navigation", "Verifying all pages load and sidebar works"),
    ("test_02_dashboard", "Phase 2: Dashboard", "KPI cards, recent activity, quick actions"),
    ("test_03_leads", "Phase 3: Leads", "CRUD operations, search, detail pages"),
    ("test_04_campaigns", "Phase 4: Campaigns", "Campaign creation, editing, status management"),
    ("test_05_templates", "Phase 5: Templates", "Template CRUD, tabs, library, blocks"),
    ("test_06_drafts_outbox", "Phase 6: Drafts & Outbox", "Draft management and email sending"),
    ("test_07_tools", "Phase 7: Tools", "AI Chat, Jina Reader, LinkedIn Tester"),
    ("test_08_assets", "Phase 8: Asset Library", "Upload, filter, copy, delete assets"),
    ("test_09_businesses", "Phase 9: Businesses", "Multi-business CRUD and switcher"),
    ("test_10_settings", "Phase 10: Settings", "App settings and AI configuration"),
    ("test_11_ai_features", "Phase 11: AI Features", "AI templates, scoring, enrichment, filters"),
]


def print_banner(recording: bool = False):
    print()
    print("=" * 70)
    print("  AI Based Email Marketing — E2E Test Suite")
    if recording:
        print("  🎬 VIDEO RECORDING ENABLED")
    print(f"  Started: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    print("=" * 70)
    print()


def print_summary(exit_code: int, duration: float, video_path: str = None):
    status = "PASSED ✅" if exit_code == 0 else "FAILED ❌"
    print()
    print("=" * 70)
    print(f"  Result: {status}")
    print(f"  Duration: {duration:.1f}s")
    print(f"  Finished: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    if video_path:
        print(f"  🎬 Video: {video_path}")
    print("=" * 70)
    print()


def main():
    args = parse_args()
    print_banner(recording=args.record)

    pytest_args = build_pytest_args(args)
    print(f"  Running: pytest {' '.join(pytest_args)}")
    print()

    start = time.time()

    # Run pytest
    try:
        import pytest
        exit_code = pytest.main(pytest_args)
    except ImportError:
        print("  ERROR: pytest not installed. Run: pip install pytest selenium")
        sys.exit(1)

    duration = time.time() - start

    # Check for video output
    video_path = os.environ.get("E2E_VIDEO_PATH")
    print_summary(exit_code, duration, video_path)

    # Check for screenshots
    screenshots_dir = os.path.join(PROJECT_ROOT, "tests", "screenshots")
    if os.path.exists(screenshots_dir):
        screenshots = [f for f in os.listdir(screenshots_dir) if f.endswith(".png")]
        if screenshots:
            print(f"  📸 {len(screenshots)} failure screenshots saved to: {screenshots_dir}")
            for s in screenshots[:10]:
                print(f"     - {s}")
            if len(screenshots) > 10:
                print(f"     ... and {len(screenshots) - 10} more")
            print()

    # Check for recordings
    recordings_dir = os.path.join(PROJECT_ROOT, "tests", "recordings")
    if os.path.exists(recordings_dir):
        recordings = sorted(
            [f for f in os.listdir(recordings_dir) if f.endswith((".mp4", ".avi"))],
            reverse=True,
        )
        if recordings:
            print(f"  🎬 Recordings in: {recordings_dir}")
            for r in recordings[:5]:
                fpath = os.path.join(recordings_dir, r)
                size_mb = os.path.getsize(fpath) / (1024 * 1024)
                print(f"     - {r} ({size_mb:.1f} MB)")
            print()

    sys.exit(exit_code)


if __name__ == "__main__":
    main()
