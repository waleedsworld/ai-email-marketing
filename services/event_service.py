"""
Event Service — Logging events and errors to CSV.
"""

import json
import traceback
from services.schemas import events_store, errors_store


class EventService:
    """Log events and errors."""

    @staticmethod
    def log(entity_type: str, entity_id: str, event_type: str, event_data: dict = None):
        """Log an event."""
        events_store.append({
            "entity_type": entity_type,
            "entity_id": entity_id,
            "event_type": event_type,
            "event_data": json.dumps(event_data or {}),
        })

    @staticmethod
    def log_error(source: str, error_type: str, message: str,
                  stack_trace: str = "", context: dict = None):
        """Log an error."""
        errors_store.append({
            "source": source,
            "error_type": error_type,
            "error_message": message,
            "stack_trace": stack_trace or traceback.format_exc(),
            "context_data": json.dumps(context or {}),
        })

    @staticmethod
    def get_recent(limit: int = 50) -> list[dict]:
        """Get recent events."""
        result = events_store.read_filtered(per_page=limit)
        return result["rows"]

    @staticmethod
    def get_for_entity(entity_type: str, entity_id: str) -> list[dict]:
        """Get events for a specific entity."""
        all_events = events_store.read_all()
        filtered = [e for e in all_events
                    if e.get("entity_type") == entity_type
                    and e.get("entity_id") == entity_id]
        filtered.sort(key=lambda e: e.get("created_at", ""), reverse=True)
        return filtered

    @staticmethod
    def get_recent_errors(limit: int = 20) -> list[dict]:
        """Get recent errors."""
        result = errors_store.read_filtered(per_page=limit)
        return result["rows"]

