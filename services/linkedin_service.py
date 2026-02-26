"""
LinkedIn Service — Wraps core_logic/linkedin_scraper.py (port 5051).
"""

import json
import requests

from services.schemas import linkedin_cache_store, leads_store
from services.block_service import BlockService
from services.event_service import EventService


class LinkedInService:
    """LinkedIn profile scraping and lead enrichment."""

    SCRAPER_URL = "http://localhost:5051/scrape"

    @staticmethod
    def scrape_profile(linkedin_url: str) -> dict:
        """Scrape a LinkedIn profile. Caches result."""
        # Check cache first
        all_cache = linkedin_cache_store.read_all()
        for entry in all_cache:
            if entry.get("linkedin_url", "").lower() == linkedin_url.lower():
                try:
                    return json.loads(entry.get("profile_json", "{}"))
                except json.JSONDecodeError:
                    break

        try:
            resp = requests.post(LinkedInService.SCRAPER_URL, json={
                "url": linkedin_url,
                "use_cache": True,
                "maximum_cache_age": 2592000,
            }, timeout=300)
            resp.raise_for_status()
            profile = resp.json()

            # Cache it
            linkedin_cache_store.append({
                "lead_id": "",
                "linkedin_url": linkedin_url,
                "profile_json": json.dumps(profile),
                "scraped_at": linkedin_cache_store._now(),
            })

            return profile
        except Exception as e:
            EventService.log_error("linkedin_scraper", "scrape_failed", str(e))
            return {"success": False, "error": str(e)}

    @staticmethod
    def enrich_lead(lead_id: str) -> dict:
        """Scrape LinkedIn for a lead and save as block."""
        lead = leads_store.read_one(lead_id)
        if not lead:
            return {"success": False, "error": "Lead not found"}

        linkedin_url = lead.get("linkedin_url", "")
        if not linkedin_url:
            return {"success": False, "error": "Lead has no LinkedIn URL"}

        profile = LinkedInService.scrape_profile(linkedin_url)
        if not profile.get("success", True):
            return profile

        # Save as block
        content = json.dumps(profile, indent=2)
        BlockService.add_block(
            lead_id=lead_id,
            block_type="linkedin_data",
            title=f"LinkedIn: {profile.get('name', 'Profile')}",
            content=content,
            source_tool="linkedin_scraper",
        )

        # Update lead fields from profile
        updates = {}
        if profile.get("headline"):
            updates["position"] = profile["headline"]
        if profile.get("location"):
            updates["city"] = profile["location"]

        if updates:
            leads_store.update(lead_id, updates)

        EventService.log("lead", lead_id, "lead.enriched",
                         {"tool": "linkedin_scraper"})

        return {"success": True, "profile": profile}

