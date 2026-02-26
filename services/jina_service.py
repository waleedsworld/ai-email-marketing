"""
Jina Service — Wraps core_logic/jina_reader.py.
"""

import sys
import os
from urllib.parse import urlparse

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "core_logic"))

from services.schemas import website_cache_store, leads_store
from services.block_service import BlockService
from services.event_service import EventService

try:
    from jina_reader import fetch_as_markdown
except Exception:
    def fetch_as_markdown(url):
        return f"[Jina Reader unavailable for {url}]"


class JinaService:
    """Web content fetching and lead enrichment."""

    @staticmethod
    def fetch_url(url: str) -> str:
        """Fetch URL as markdown. Cache result."""
        domain = urlparse(url).netloc if url.startswith("http") else url

        # Check cache
        all_cache = website_cache_store.read_all()
        for entry in all_cache:
            if entry.get("domain", "").lower() == domain.lower():
                return entry.get("markdown_content", "")

        try:
            markdown = fetch_as_markdown(url)

            # Cache it
            website_cache_store.append({
                "lead_id": "",
                "domain": domain,
                "markdown_content": markdown[:50000],  # Limit size
                "fetched_at": website_cache_store._now(),
            })

            return markdown
        except Exception as e:
            EventService.log_error("jina_reader", "fetch_failed", str(e))
            return f"[Error fetching {url}: {e}]"

    @staticmethod
    def enrich_lead_website(lead_id: str) -> str:
        """Fetch lead's company website and save as block."""
        lead = leads_store.read_one(lead_id)
        if not lead:
            return "[Lead not found]"

        website = lead.get("org_website", "")
        if not website:
            return "[Lead has no company website]"

        if not website.startswith("http"):
            website = "https://" + website

        markdown = JinaService.fetch_url(website)

        BlockService.add_block(
            lead_id=lead_id,
            block_type="website_markdown",
            title=f"Website: {lead.get('org_name', website)}",
            content=markdown[:10000],
            source_tool="jina_reader",
        )

        EventService.log("lead", lead_id, "lead.enriched",
                         {"tool": "jina_reader", "url": website})

        return markdown

