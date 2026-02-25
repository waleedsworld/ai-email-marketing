"""
Block Service — Notion-like content blocks per lead.
"""

from services.schemas import blocks_store
from services.event_service import EventService


class BlockService:
    """CRUD for lead blocks."""

    @staticmethod
    def get_blocks(lead_id: str) -> list[dict]:
        """Get all blocks for a lead, sorted by sort_order then created_at."""
        all_blocks = blocks_store.read_all()
        lead_blocks = [b for b in all_blocks if b.get("lead_id") == lead_id]
        # Pinned first, then by sort_order
        lead_blocks.sort(key=lambda b: (
            b.get("pinned", "false") != "true",
            int(b.get("sort_order", "999")),
            b.get("created_at", ""),
        ))
        return lead_blocks

    @staticmethod
    def add_block(lead_id: str, block_type: str, title: str,
                  content: str, source_tool: str = "manual") -> dict:
        """Add a new block to a lead."""
        existing = BlockService.get_blocks(lead_id)
        max_order = max((int(b.get("sort_order", "0")) for b in existing), default=0)

        block = blocks_store.append({
            "lead_id": lead_id,
            "block_type": block_type,
            "title": title,
            "content": content,
            "source_tool": source_tool,
            "sort_order": str(max_order + 1),
            "pinned": "false",
        })
        EventService.log("lead", lead_id, "block.added",
                         {"block_id": block["id"], "block_type": block_type})
        return block

    @staticmethod
    def update_block(block_id: str, fields: dict) -> dict | None:
        result = blocks_store.update(block_id, fields)
        if result:
            EventService.log("lead", result.get("lead_id", ""), "block.updated",
                             {"block_id": block_id})
        return result

    @staticmethod
    def delete_block(block_id: str) -> bool:
        block = blocks_store.read_one(block_id)
        result = blocks_store.delete(block_id)
        if result and block:
            EventService.log("lead", block.get("lead_id", ""), "block.deleted",
                             {"block_id": block_id})
        return result

    @staticmethod
    def toggle_pin(block_id: str) -> dict | None:
        block = blocks_store.read_one(block_id)
        if not block:
            return None
        new_pinned = "false" if block.get("pinned") == "true" else "true"
        return blocks_store.update(block_id, {"pinned": new_pinned})

    @staticmethod
    def reorder_blocks(lead_id: str, block_ids_ordered: list[str]) -> bool:
        for i, bid in enumerate(block_ids_ordered):
            blocks_store.update(bid, {"sort_order": str(i + 1)})
        return True

    @staticmethod
    def generate_ai_blocks(lead_id: str, analysis: dict) -> list[dict]:
        """Create multiple typed blocks from AI analysis results."""
        created = []

        block_map = {
            "company_summary": ("ai_company_summary", "Company Summary"),
            "pain_points": ("ai_pain_points", "Key Pain Points"),
            "recommended_approach": ("ai_approach", "Recommended Approach"),
            "personalization_hooks": ("ai_hooks", "Personalization Hooks"),
        }

        for key, (block_type, title) in block_map.items():
            content = analysis.get(key)
            if not content:
                continue

            # Convert lists to bullet points
            if isinstance(content, list):
                content = "\n".join(f"• {item}" for item in content)

            block = BlockService.add_block(
                lead_id, block_type, title, content, "ai_analysis"
            )
            created.append(block)

        return created

    @staticmethod
    def get_blocks_by_type(lead_id: str, block_type: str) -> list[dict]:
        """Get blocks of a specific type for a lead."""
        all_blocks = BlockService.get_blocks(lead_id)
        return [b for b in all_blocks if b.get("block_type") == block_type]

