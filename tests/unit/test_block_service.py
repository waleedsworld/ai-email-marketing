"""
Unit tests for services.block_service.BlockService.

The service's module-level ``blocks_store`` singleton is swapped for an
isolated temp store, and event logging is stubbed, so these tests never
touch the real data directory.
"""

import pytest

import services.block_service as bs_module
from services.block_service import BlockService
from services.schemas import LEAD_BLOCKS_HEADERS

pytestmark = pytest.mark.unit


@pytest.fixture(autouse=True)
def isolated_blocks(monkeypatch, make_store):
    store = make_store("lead_blocks.csv", LEAD_BLOCKS_HEADERS)
    monkeypatch.setattr(bs_module, "blocks_store", store)
    monkeypatch.setattr(bs_module.EventService, "log", staticmethod(lambda *a, **k: None))
    return store


def test_add_block_increments_sort_order():
    b1 = BlockService.add_block("lead-1", "note", "First", "content one")
    b2 = BlockService.add_block("lead-1", "note", "Second", "content two")
    assert b1["sort_order"] == "1"
    assert b2["sort_order"] == "2"
    assert b1["pinned"] == "false"


def test_get_blocks_only_returns_that_lead():
    BlockService.add_block("lead-1", "note", "A", "x")
    BlockService.add_block("lead-2", "note", "B", "y")
    blocks = BlockService.get_blocks("lead-1")
    assert len(blocks) == 1
    assert blocks[0]["title"] == "A"


def test_pinned_blocks_sort_first():
    BlockService.add_block("lead-1", "note", "Unpinned", "x")
    pinned = BlockService.add_block("lead-1", "note", "Pinned", "y")
    BlockService.toggle_pin(pinned["id"])
    blocks = BlockService.get_blocks("lead-1")
    assert blocks[0]["title"] == "Pinned"
    assert blocks[0]["pinned"] == "true"


def test_toggle_pin_flips_value():
    b = BlockService.add_block("lead-1", "note", "T", "x")
    toggled = BlockService.toggle_pin(b["id"])
    assert toggled["pinned"] == "true"
    toggled_again = BlockService.toggle_pin(b["id"])
    assert toggled_again["pinned"] == "false"


def test_toggle_pin_missing_returns_none():
    assert BlockService.toggle_pin("ghost") is None


def test_delete_block():
    b = BlockService.add_block("lead-1", "note", "T", "x")
    assert BlockService.delete_block(b["id"]) is True
    assert BlockService.get_blocks("lead-1") == []


def test_reorder_blocks():
    b1 = BlockService.add_block("lead-1", "note", "One", "1")
    b2 = BlockService.add_block("lead-1", "note", "Two", "2")
    b3 = BlockService.add_block("lead-1", "note", "Three", "3")
    BlockService.reorder_blocks("lead-1", [b3["id"], b1["id"], b2["id"]])
    titles = [b["title"] for b in BlockService.get_blocks("lead-1")]
    assert titles == ["Three", "One", "Two"]


def test_get_blocks_by_type():
    BlockService.add_block("lead-1", "note", "N", "x")
    BlockService.add_block("lead-1", "task", "T", "y")
    notes = BlockService.get_blocks_by_type("lead-1", "note")
    assert len(notes) == 1
    assert notes[0]["block_type"] == "note"


def test_generate_ai_blocks_converts_lists_to_bullets():
    analysis = {
        "company_summary": "A fast-growing SaaS company.",
        "pain_points": ["Slow onboarding", "High churn"],
        "recommended_approach": "Lead with the onboarding win.",
        "personalization_hooks": ["Recent Series B", "New VP of Sales"],
        "irrelevant_key": "ignored",
    }
    created = BlockService.generate_ai_blocks("lead-1", analysis)
    assert len(created) == 4
    by_type = {b["block_type"]: b for b in created}
    assert by_type["ai_company_summary"]["content"] == "A fast-growing SaaS company."
    assert by_type["ai_pain_points"]["content"] == "• Slow onboarding\n• High churn"
    assert by_type["ai_hooks"]["content"] == "• Recent Series B\n• New VP of Sales"
    assert all(b["source_tool"] == "ai_analysis" for b in created)


def test_generate_ai_blocks_skips_empty_values():
    created = BlockService.generate_ai_blocks("lead-1", {"company_summary": "", "pain_points": []})
    assert created == []
