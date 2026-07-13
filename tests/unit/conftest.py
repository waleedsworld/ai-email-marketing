"""
Shared fixtures for the pure-Python unit suite.

These tests never touch a browser or the network. Where a service is backed
by a module-level ``CSVStore`` singleton (which normally points at the real
``data/`` directory), the ``isolated_stores`` fixture swaps in throwaway
stores under a temp directory so tests stay hermetic and never mutate repo
data.
"""

import os
import sys

import pytest

# Ensure project root is importable even if this suite is run on its own.
PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
if PROJECT_ROOT not in sys.path:
    sys.path.insert(0, PROJECT_ROOT)


@pytest.fixture
def make_store(tmp_path):
    """Factory that builds an isolated CSVStore under a temp directory."""
    from services.csv_store import CSVStore

    def _make(name, headers):
        return CSVStore(os.path.join(str(tmp_path), name), headers)

    return _make
