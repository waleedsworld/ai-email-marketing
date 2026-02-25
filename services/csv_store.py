"""
CSV Store — Atomic CSV read/write utility with thread locking.
All persistence in the app goes through this class.
"""

import csv
import io
import os
import threading
import uuid
from datetime import datetime, timezone
from typing import Optional


class CSVStore:
    """Thread-safe CSV file store with atomic writes."""

    # Class-level locks per filepath
    _locks: dict[str, threading.Lock] = {}
    _locks_lock = threading.Lock()

    def __init__(self, filepath: str, headers: list[str]):
        self.filepath = os.path.abspath(filepath)
        self.headers = headers
        self._ensure_lock()
        self._ensure_file()

    def _ensure_lock(self):
        with CSVStore._locks_lock:
            if self.filepath not in CSVStore._locks:
                CSVStore._locks[self.filepath] = threading.Lock()
        self._lock = CSVStore._locks[self.filepath]

    def _ensure_file(self):
        """Create the CSV file with headers if it doesn't exist."""
        if not os.path.exists(self.filepath):
            os.makedirs(os.path.dirname(self.filepath), exist_ok=True)
            with open(self.filepath, "w", newline="", encoding="utf-8") as f:
                writer = csv.DictWriter(f, fieldnames=self.headers)
                writer.writeheader()

    @staticmethod
    def _now() -> str:
        return datetime.now(timezone.utc).isoformat()

    @staticmethod
    def _new_id() -> str:
        return str(uuid.uuid4())

    # ── Read operations (no lock needed) ──

    def read_all(self) -> list[dict]:
        """Read all rows from the CSV."""
        if not os.path.exists(self.filepath):
            return []
        with open(self.filepath, "r", newline="", encoding="utf-8") as f:
            reader = csv.DictReader(f)
            return list(reader)

    def read_one(self, row_id: str) -> Optional[dict]:
        """Read a single row by id."""
        for row in self.read_all():
            if row.get("id") == row_id:
                return row
        return None

    def read_filtered(self, filters: Optional[dict] = None,
                      search: Optional[str] = None,
                      search_fields: Optional[list[str]] = None,
                      sort_by: Optional[str] = None,
                      sort_desc: bool = False,
                      page: int = 1,
                      per_page: int = 50) -> dict:
        """Read with filtering, searching, sorting, and pagination."""
        rows = self.read_all()

        # Apply filters (exact match or comma-separated list contains)
        if filters:
            for key, value in filters.items():
                if value is None or value == "":
                    continue
                rows = [r for r in rows if r.get(key, "").lower() == str(value).lower()]

        # Apply search
        if search and search_fields:
            search_lower = search.lower()
            rows = [r for r in rows
                    if any(search_lower in r.get(f, "").lower() for f in search_fields)]

        total = len(rows)

        # Sort
        if sort_by:
            rows.sort(key=lambda r: r.get(sort_by, ""), reverse=sort_desc)
        else:
            # Default: newest first by created_at
            rows.sort(key=lambda r: r.get("created_at", ""), reverse=True)

        # Paginate
        start = (page - 1) * per_page
        end = start + per_page
        paginated = rows[start:end]

        return {
            "rows": paginated,
            "total": total,
            "page": page,
            "per_page": per_page,
            "total_pages": max(1, (total + per_page - 1) // per_page),
        }

    def count(self, filters: Optional[dict] = None) -> int:
        """Count rows, optionally filtered."""
        rows = self.read_all()
        if filters:
            for key, value in filters.items():
                if value is None or value == "":
                    continue
                rows = [r for r in rows if r.get(key, "").lower() == str(value).lower()]
        return len(rows)

    # ── Write operations (locked + atomic) ──

    def _atomic_write(self, rows: list[dict]):
        """Write rows atomically using temp file + rename."""
        tmp_path = self.filepath + ".tmp"
        with open(tmp_path, "w", newline="", encoding="utf-8") as f:
            writer = csv.DictWriter(f, fieldnames=self.headers, extrasaction="ignore")
            writer.writeheader()
            writer.writerows(rows)
        os.replace(tmp_path, self.filepath)

    def append(self, row: dict) -> dict:
        """Append a single row. Auto-adds id and timestamps."""
        row.setdefault("id", self._new_id())
        now = self._now()
        row.setdefault("created_at", now)
        row.setdefault("updated_at", now)

        with self._lock:
            rows = self.read_all()
            rows.append(row)
            self._atomic_write(rows)
        return row

    def append_many(self, new_rows: list[dict]) -> list[dict]:
        """Append multiple rows."""
        now = self._now()
        for row in new_rows:
            row.setdefault("id", self._new_id())
            row.setdefault("created_at", now)
            row.setdefault("updated_at", now)

        with self._lock:
            rows = self.read_all()
            rows.extend(new_rows)
            self._atomic_write(rows)
        return new_rows

    def update(self, row_id: str, fields: dict) -> Optional[dict]:
        """Update a row by id. Returns updated row or None."""
        fields["updated_at"] = self._now()

        with self._lock:
            rows = self.read_all()
            updated = None
            for i, row in enumerate(rows):
                if row.get("id") == row_id:
                    row.update(fields)
                    updated = row
                    break
            if updated:
                self._atomic_write(rows)
        return updated

    def delete(self, row_id: str) -> bool:
        """Delete a row by id."""
        with self._lock:
            rows = self.read_all()
            original_len = len(rows)
            rows = [r for r in rows if r.get("id") != row_id]
            if len(rows) < original_len:
                self._atomic_write(rows)
                return True
        return False

    def delete_many(self, row_ids: list[str]) -> int:
        """Delete multiple rows by ids. Returns count deleted."""
        ids_set = set(row_ids)
        with self._lock:
            rows = self.read_all()
            original_len = len(rows)
            rows = [r for r in rows if r.get("id") not in ids_set]
            deleted = original_len - len(rows)
            if deleted > 0:
                self._atomic_write(rows)
        return deleted

    def upsert(self, row_id: str, row: dict) -> dict:
        """Update if exists, insert if not."""
        existing = self.read_one(row_id)
        if existing:
            return self.update(row_id, row)
        row["id"] = row_id
        return self.append(row)

