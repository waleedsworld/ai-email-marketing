"""
Unit tests for the A/B testing harness.
=======================================
These exercise the assignment logic, the event hook, and the reporting
aggregation directly through Flask's test client — no browser required.
"""

import importlib
import os
import shutil
import tempfile

import pytest

from services.ab_service import ABService, EVENT_EXPOSURE, EVENT_CONVERSION


# ── Assignment logic (pure) ──

def test_assignment_is_deterministic():
    a = ABService.assign("visitor-123", "hero_copy", ["A", "B"])
    b = ABService.assign("visitor-123", "hero_copy", ["A", "B"])
    assert a == b


def test_assignment_only_returns_known_variants():
    variants = ["control", "bold", "minimal"]
    for i in range(200):
        assert ABService.assign(f"v{i}", "exp", variants) in variants


def test_assignment_split_is_roughly_even():
    counts = {"A": 0, "B": 0}
    for i in range(4000):
        counts[ABService.assign(f"visitor-{i}", "split_test", ["A", "B"])] += 1
    # Each arm should land within a loose band of the 50/50 ideal.
    assert 0.42 < counts["A"] / 4000 < 0.58


def test_weights_bias_traffic():
    counts = {"A": 0, "B": 0}
    for i in range(4000):
        v = ABService.assign(f"visitor-{i}", "weighted", ["A", "B"], [0.9, 0.1])
        counts[v] += 1
    assert counts["A"] > counts["B"] * 3


def test_assign_rejects_empty_variants():
    with pytest.raises(ValueError):
        ABService.assign("v", "exp", [])


# ── End-to-end through the Flask app ──

@pytest.fixture()
def client():
    import app as flask_app_module

    # Point stores at a throwaway data dir so tests never touch real CSVs.
    tmp_dir = tempfile.mkdtemp(prefix="ab_test_data_")
    import services.schemas as schemas
    schemas.ab_events_store.filepath = os.path.join(tmp_dir, "ab_events.csv")
    schemas.ab_events_store._ensure_lock()
    schemas.ab_events_store._ensure_file()

    flask_app_module.app.config["TESTING"] = True
    with flask_app_module.app.test_client() as c:
        yield c

    shutil.rmtree(tmp_dir, ignore_errors=True)


def test_track_endpoint_records_and_reports(client):
    exp = "cta_experiment"
    client.post("/ab/track", json={"experiment": exp, "variant": "A", "event": EVENT_EXPOSURE})
    client.post("/ab/track", json={"experiment": exp, "variant": "A", "event": EVENT_CONVERSION})

    resp = client.get(f"/ab/results?experiment={exp}")
    assert resp.status_code == 200
    results = resp.get_json()["results"]
    row = next(r for r in results if r["variant"] == "A")
    assert row["conversions"] == 1


def test_track_requires_experiment_and_variant(client):
    resp = client.post("/ab/track", json={"experiment": "", "variant": ""})
    assert resp.status_code == 400


def test_visitor_id_is_assigned_and_sticky(client):
    client.get("/ab/results")  # any request triggers before_request
    with client.session_transaction() as sess:
        first = sess.get("ab_visitor_id")
    assert first
    client.get("/ab/results")
    with client.session_transaction() as sess:
        assert sess.get("ab_visitor_id") == first
