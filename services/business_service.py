"""
Business Service — Multi-tenant business management.
Sign up a business from just a URL: Jina fetches the site, AI extracts details.
"""

import json
import re
from urllib.parse import urlparse

from services.schemas import businesses_store, business_assets_store
from services.event_service import EventService
from services.jina_service import JinaService
from services.ai_service import AIService


class BusinessService:
    """Business CRUD + AI-powered signup from URL."""

    # ── CRUD ──

    @staticmethod
    def get_all_businesses(page=1, per_page=50) -> dict:
        return businesses_store.read_filtered(page=page, per_page=per_page)

    @staticmethod
    def get_business(business_id: str) -> dict | None:
        return businesses_store.read_one(business_id)

    @staticmethod
    def create_business(data: dict) -> dict:
        data.setdefault("status", "active")
        data.setdefault("ai_temperature", "0.7")
        biz = businesses_store.append(data)
        EventService.log("business", biz["id"], "business.created",
                         {"name": data.get("name")})
        return biz

    @staticmethod
    def update_business(business_id: str, data: dict) -> dict | None:
        result = businesses_store.update(business_id, data)
        if result:
            EventService.log("business", business_id, "business.updated",
                             {"fields": list(data.keys())})
        return result

    @staticmethod
    def delete_business(business_id: str) -> bool:
        result = businesses_store.delete(business_id)
        if result:
            EventService.log("business", business_id, "business.deleted")
        return result

    # ── AI-Powered Signup from URL ──

    @classmethod
    def signup_from_url(cls, url: str) -> dict:
        """
        Create a business from just a URL:
        1. Jina fetches the website content
        2. AI extracts company details
        3. Business record created
        Returns the extracted data (not yet saved) for user review.
        """
        # Normalize URL
        if not url.startswith("http"):
            url = "https://" + url

        # Extract domain
        parsed = urlparse(url)
        domain = parsed.netloc or parsed.path
        domain = re.sub(r"^www\.", "", domain)

        # Fetch website content via Jina
        markdown_content = JinaService.fetch_url(url)

        if markdown_content.startswith("[Error") or markdown_content.startswith("[Jina"):
            return {
                "success": False,
                "error": f"Could not fetch website: {markdown_content}",
                "domain": domain,
                "website_url": url,
            }

        # Truncate for AI context window
        content_for_ai = markdown_content[:8000]

        # AI extraction
        prompt = f"""Analyze this website content and extract business information.
Return ONLY a valid JSON object with these keys (use empty string if not found):

{{
  "name": "Company Name",
  "industry": "Industry/Sector",
  "description": "Brief 2-3 sentence description of what the company does",
  "what_they_sell": "Products or services they offer (comma-separated list)",
  "contact_email": "Contact email if found",
  "contact_phone": "Phone number if found",
  "address": "Physical address if found",
  "city": "City",
  "state": "State/Province",
  "country": "Country",
  "logo_url": "Logo URL if found in the content"
}}

Website content from {url}:
{content_for_ai}"""

        system_prompt = (
            "You are a business intelligence extraction assistant. "
            "Extract structured data from website content. "
            "Return ONLY valid JSON, no markdown formatting, no code fences."
        )

        ai_response = AIService.chat(prompt, system_prompt=system_prompt)

        # Parse AI response
        extracted = cls._parse_ai_json(ai_response)

        # Merge with known data
        extracted["domain"] = domain
        extracted["website_url"] = url
        extracted["success"] = True
        extracted["raw_markdown"] = markdown_content[:5000]

        return extracted

    @classmethod
    def confirm_signup(cls, data: dict) -> dict:
        """Confirm and save a business after user review of extracted data."""
        # Remove non-schema fields
        clean = {k: v for k, v in data.items()
                 if k in [h for h in businesses_store.headers if h not in ("id", "created_at", "updated_at")]}

        business = cls.create_business(clean)

        # Save the raw website content as an asset
        if data.get("raw_markdown"):
            business_assets_store.append({
                "business_id": business["id"],
                "asset_type": "website_content",
                "name": f"Website: {data.get('domain', '')}",
                "content": data["raw_markdown"],
                "metadata_json": json.dumps({"url": data.get("website_url", "")}),
            })

        return business

    @staticmethod
    def _parse_ai_json(text: str) -> dict:
        """Parse JSON from AI response, handling markdown code fences."""
        # Strip markdown code fences
        text = text.strip()
        if text.startswith("```"):
            lines = text.split("\n")
            # Remove first and last lines (fences)
            lines = [l for l in lines if not l.strip().startswith("```")]
            text = "\n".join(lines)

        try:
            return json.loads(text)
        except (json.JSONDecodeError, TypeError):
            # Try to find JSON object in the text
            match = re.search(r'\{[^{}]*(?:\{[^{}]*\}[^{}]*)*\}', text, re.DOTALL)
            if match:
                try:
                    return json.loads(match.group())
                except json.JSONDecodeError:
                    pass
            return {
                "name": "",
                "industry": "",
                "description": text[:500] if text else "",
                "what_they_sell": "",
                "contact_email": "",
                "contact_phone": "",
                "address": "",
                "city": "",
                "state": "",
                "country": "",
                "logo_url": "",
            }

    # ── Assets ──

    @staticmethod
    def get_assets(business_id: str, asset_type: str = None) -> list[dict]:
        all_assets = business_assets_store.read_all()
        assets = [a for a in all_assets if a.get("business_id") == business_id]
        if asset_type:
            assets = [a for a in assets if a.get("asset_type") == asset_type]
        return assets

    @staticmethod
    def add_asset(business_id: str, asset_type: str, name: str,
                  content: str, metadata: dict = None) -> dict:
        return business_assets_store.append({
            "business_id": business_id,
            "asset_type": asset_type,
            "name": name,
            "content": content,
            "metadata_json": json.dumps(metadata or {}),
        })

    @staticmethod
    def delete_asset(asset_id: str) -> bool:
        return business_assets_store.delete(asset_id)

    # ── Business Stats ──

    @staticmethod
    def get_business_stats(business_id: str) -> dict:
        """Get aggregate stats for a business."""
        from services.schemas import (
            leads_store, campaigns_store, drafts_store,
            sent_emails_store, templates_store,
        )

        all_leads = leads_store.read_all()
        biz_leads = [l for l in all_leads if l.get("business_id") == business_id]

        all_campaigns = campaigns_store.read_all()
        biz_campaigns = [c for c in all_campaigns if c.get("business_id") == business_id]

        all_drafts = drafts_store.read_all()
        biz_drafts = [d for d in all_drafts if d.get("business_id") == business_id]

        all_sent = sent_emails_store.read_all()
        biz_sent = [s for s in all_sent if s.get("business_id") == business_id]

        all_templates = templates_store.read_all()
        biz_templates = [t for t in all_templates if t.get("business_id") == business_id]

        return {
            "total_leads": len(biz_leads),
            "total_campaigns": len(biz_campaigns),
            "active_campaigns": sum(1 for c in biz_campaigns if c.get("status") == "active"),
            "total_drafts": len(biz_drafts),
            "pending_drafts": sum(1 for d in biz_drafts if d.get("status") == "pending"),
            "total_sent": len(biz_sent),
            "sent_success": sum(1 for s in biz_sent if s.get("status") == "sent"),
            "sent_failed": sum(1 for s in biz_sent if s.get("status") == "failed"),
            "total_templates": len(biz_templates),
        }

