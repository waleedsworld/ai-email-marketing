"""
Unit tests for services.csv_store.CSVStore.

Covers the full CRUD surface, filtering/search/sort/pagination, auto id +
timestamp generation, atomic writes, and concurrent-write safety. Every test
uses a temp file so nothing touches the real data directory.
"""

import csv
import os
import threading

import pytest

from services.csv_store import CSVStore

pytestmark = pytest.mark.unit

HEADERS = ["id", "name", "status", "score", "created_at", "updated_at"]


@pytest.fixture
def store(tmp_path):
    return CSVStore(os.path.join(str(tmp_path), "widgets.csv"), HEADERS)


# ── File / header bootstrap ──

def test_file_created_with_headers(tmp_path):
    path = os.path.join(str(tmp_path), "nested", "dir", "items.csv")
    CSVStore(path, HEADERS)
    assert os.path.exists(path)
    with open(path, newline="", encoding="utf-8") as f:
        assert next(csv.reader(f)) == HEADERS


def test_read_all_empty(store):
    assert store.read_all() == []


# ── append / auto fields ──

def test_append_assigns_id_and_timestamps(store):
    row = store.append({"name": "Acme", "status": "new"})
    assert row["id"]
    assert row["created_at"]
    assert row["updated_at"]
    persisted = store.read_one(row["id"])
    assert persisted["name"] == "Acme"
    assert persisted["status"] == "new"


def test_append_respects_provided_id(store):
    row = store.append({"id": "fixed-1", "name": "Acme"})
    assert row["id"] == "fixed-1"
    assert store.read_one("fixed-1")["name"] == "Acme"


def test_new_id_is_unique(store):
    ids = {store.append({"name": str(i)})["id"] for i in range(25)}
    assert len(ids) == 25


def test_append_many(store):
    rows = store.append_many([{"name": "a"}, {"name": "b"}, {"name": "c"}])
    assert len(rows) == 3
    assert all(r["id"] for r in rows)
    assert store.count() == 3


# ── read_one ──

def test_read_one_found_and_missing(store):
    row = store.append({"name": "findme"})
    assert store.read_one(row["id"])["name"] == "findme"
    assert store.read_one("does-not-exist") is None


# ── update ──

def test_update_changes_fields_and_bumps_updated_at(store):
    row = store.append({"name": "old", "status": "new"})
    original_updated = row["updated_at"]
    result = store.update(row["id"], {"name": "new", "status": "won"})
    assert result["name"] == "new"
    assert result["status"] == "won"
    # updated_at is refreshed on every update
    assert result["updated_at"] >= original_updated
    # persisted
    assert store.read_one(row["id"])["name"] == "new"


def test_update_missing_returns_none(store):
    assert store.update("nope", {"name": "x"}) is None


# ── delete ──

def test_delete(store):
    row = store.append({"name": "temp"})
    assert store.delete(row["id"]) is True
    assert store.read_one(row["id"]) is None
    # deleting again is a no-op
    assert store.delete(row["id"]) is False


def test_delete_many(store):
    rows = store.append_many([{"name": str(i)} for i in range(5)])
    ids = [rows[0]["id"], rows[2]["id"], rows[4]["id"]]
    deleted = store.delete_many(ids)
    assert deleted == 3
    assert store.count() == 2


def test_delete_many_ignores_unknown_ids(store):
    rows = store.append_many([{"name": "a"}, {"name": "b"}])
    deleted = store.delete_many([rows[0]["id"], "ghost"])
    assert deleted == 1
    assert store.count() == 1


# ── upsert ──

def test_upsert_inserts_then_updates(store):
    created = store.upsert("k1", {"name": "first"})
    assert created["id"] == "k1"
    assert store.count() == 1
    updated = store.upsert("k1", {"name": "second"})
    assert updated["name"] == "second"
    assert store.count() == 1


# ── count ──

def test_count_with_filters(store):
    store.append_many([
        {"name": "a", "status": "new"},
        {"name": "b", "status": "new"},
        {"name": "c", "status": "won"},
    ])
    assert store.count() == 3
    assert store.count({"status": "new"}) == 2
    assert store.count({"status": "won"}) == 1
    # empty-string filter value is ignored
    assert store.count({"status": ""}) == 3


# ── read_filtered ──

def test_filter_is_case_insensitive(store):
    store.append({"name": "a", "status": "New"})
    store.append({"name": "b", "status": "won"})
    res = store.read_filtered(filters={"status": "new"})
    assert res["total"] == 1
    assert res["rows"][0]["name"] == "a"


def test_search_across_fields(store):
    store.append({"name": "Alpha Widget", "status": "new"})
    store.append({"name": "Beta Gadget", "status": "new"})
    res = store.read_filtered(search="widget", search_fields=["name"])
    assert res["total"] == 1
    assert res["rows"][0]["name"] == "Alpha Widget"


def test_search_no_match(store):
    store.append({"name": "Alpha", "status": "new"})
    res = store.read_filtered(search="zzz", search_fields=["name"])
    assert res["total"] == 0
    assert res["rows"] == []


def test_sort_ascending_and_descending(store):
    store.append({"name": "b", "score": "2"})
    store.append({"name": "a", "score": "1"})
    store.append({"name": "c", "score": "3"})
    asc = store.read_filtered(sort_by="name")
    assert [r["name"] for r in asc["rows"]] == ["a", "b", "c"]
    desc = store.read_filtered(sort_by="name", sort_desc=True)
    assert [r["name"] for r in desc["rows"]] == ["c", "b", "a"]


def test_pagination(store):
    store.append_many([{"name": f"row-{i:02d}", "score": str(i)} for i in range(10)])
    page1 = store.read_filtered(sort_by="name", page=1, per_page=4)
    page2 = store.read_filtered(sort_by="name", page=2, per_page=4)
    page3 = store.read_filtered(sort_by="name", page=3, per_page=4)
    assert page1["total"] == 10
    assert page1["total_pages"] == 3
    assert len(page1["rows"]) == 4
    assert len(page2["rows"]) == 4
    assert len(page3["rows"]) == 2
    # no overlap between pages
    names = [r["name"] for r in page1["rows"] + page2["rows"] + page3["rows"]]
    assert len(set(names)) == 10


def test_total_pages_at_least_one_when_empty(store):
    res = store.read_filtered()
    assert res["total"] == 0
    assert res["total_pages"] == 1


# ── atomic write leaves no temp file, extra keys ignored ──

def test_extra_keys_are_dropped_on_write(store):
    store.append({"name": "x", "not_a_header": "should-vanish"})
    with open(store.filepath, newline="", encoding="utf-8") as f:
        header = next(csv.reader(f))
    assert "not_a_header" not in header
    assert header == HEADERS


def test_no_tmp_file_left_behind(store):
    store.append({"name": "x"})
    assert not os.path.exists(store.filepath + ".tmp")


# ── concurrency ──

def test_concurrent_appends_are_all_persisted(store):
    def worker(n):
        store.append({"name": f"t{n}"})

    threads = [threading.Thread(target=worker, args=(i,)) for i in range(40)]
    for t in threads:
        t.start()
    for t in threads:
        t.join()
    assert store.count() == 40
    # every row is intact / no header corruption
    names = {r["name"] for r in store.read_all()}
    assert len(names) == 40
