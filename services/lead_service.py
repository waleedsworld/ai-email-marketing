"""
Lead Service — Wraps core_logic/main.py (Apify lead scraper) + CSV fallback.
Includes auto-enrichment pipeline (Phase 3).
"""

import csv
import io
import re
from urllib.parse import urlparse

import requests

from services.schemas import leads_store
from services.event_service import EventService


class LeadService:
    """Lead management: fetch, import, CRUD, scoring, dedup, enrichment."""

    APIFY_URL = "http://localhost:5050/leads"

    # ── Field mapping from Apify to our schema ──
    FIELD_MAP = {
        "personId": "person_id",
        "firstName": "first_name",
        "lastName": "last_name",
        "fullName": "full_name",
        "email": "email",
        "linkedinUrl": "linkedin_url",
        "position": "position",
        "seniority": "seniority",
        "functional": "functional",
        "city": "city",
        "state": "state",
        "country": "country",
        "organizationName": "org_name",
        "organizationWebsite": "org_website",
        "organizationLinkedinUrl": "org_linkedin_url",
        "organizationFoundedYear": "org_founded_year",
        "organizationIndustry": "org_industry",
        "organizationSize": "org_size",
        "organizationCity": "org_city",
        "organizationState": "org_state",
        "organizationCountry": "org_country",
        "organizationDescription": "org_description",
        "organizationSpecialities": "org_specialities",
    }

    # All Apify supported filter fields
    SUPPORTED_FIELDS = [
        "personCountry", "personState", "seniority", "functional",
        "personTitle", "firstName", "lastName",
        "industry", "industryKeywords", "companyEmployeeSize",
        "revenue", "businessModel", "fundingType",
        "fundingFromDate", "fundingToDate",
        "companyCountry", "companyState", "companyDomain",
        "contactEmailStatus", "totalResults", "includeEmails",
    ]

    @classmethod
    def _normalize_lead(cls, raw: dict, source: str = "apify") -> dict:
        """Normalize a raw lead dict to our schema."""
        lead = {}
        for raw_key, our_key in cls.FIELD_MAP.items():
            val = raw.get(raw_key, "")
            if val is None:
                val = ""
            lead[our_key] = str(val).strip()

        # Normalize email status
        lead["email_status"] = raw.get("contactEmailStatus", raw.get("email_status", ""))

        # Normalize LinkedIn URL
        if lead.get("linkedin_url"):
            lead["linkedin_url"] = cls._normalize_linkedin_url(lead["linkedin_url"])

        # Build full_name if missing
        if not lead.get("full_name"):
            parts = [lead.get("first_name", ""), lead.get("last_name", "")]
            lead["full_name"] = " ".join(p for p in parts if p).strip()

        lead["source"] = source
        lead["status"] = "new"
        lead["tags"] = ""
        lead["score"] = str(cls.compute_score(lead))
        lead["enrichment_status"] = ""
        lead["last_enriched_at"] = ""

        return lead

    @staticmethod
    def _normalize_linkedin_url(url: str) -> str:
        """Normalize LinkedIn URL to canonical form."""
        if not url:
            return ""
        url = url.strip().rstrip("/")
        url = re.sub(r"\?.*$", "", url)  # strip query params
        if not url.startswith("http"):
            url = "https://www.linkedin.com/in/" + url
        return url

    @staticmethod
    def _normalize_domain(url: str) -> str:
        """Extract clean domain from URL."""
        if not url:
            return ""
        url = url.strip().lower()
        if not url.startswith("http"):
            url = "https://" + url
        try:
            parsed = urlparse(url)
            domain = parsed.netloc or parsed.path
            domain = re.sub(r"^www\.", "", domain)
            return domain
        except Exception:
            return url

    @staticmethod
    def compute_score(lead: dict) -> int:
        """Rule-based lead score 0-100."""
        score = 0
        if lead.get("email"):
            score += 20
        if lead.get("email_status", "").lower() == "verified":
            score += 15
        if lead.get("linkedin_url"):
            score += 10
        if lead.get("org_name"):
            score += 10
        if lead.get("position"):
            score += 10
        if lead.get("country"):
            score += 5
        if lead.get("org_industry"):
            score += 5
        if lead.get("first_name") and lead.get("last_name"):
            score += 5
        if lead.get("org_website"):
            score += 5
        if lead.get("seniority"):
            score += 5
        if lead.get("org_size"):
            score += 5
        if lead.get("functional"):
            score += 5
        return min(score, 100)

    @classmethod
    def fetch_leads(cls, filters: dict, business_id: str = "", force_new: bool = False) -> dict:
        """
        Fetch leads from Apify (primary) or CSV fallback.
        If force_new=True, always call Apify live — never fall back to cache.
        Returns {"leads": [...], "source": "live"|"cache"|"error", "count": N}
        """
        try:
            resp = requests.post(cls.APIFY_URL, json=filters, timeout=600)
            resp.raise_for_status()
            data = resp.json()
            raw_leads = data.get("leads", [])
            source = "live"
        except requests.ConnectionError:
            msg = (f"Cannot connect to Apify service at {cls.APIFY_URL}. "
                   "Is main.py running on port 5050?")
            EventService.log_error("apify", "fetch_failed", msg)
            if force_new:
                return {
                    "leads": [], "source": "error", "count": 0, "duplicates": 0,
                    "error": msg,
                }
            return cls._fallback_cache(filters)
        except requests.HTTPError as e:
            status = e.response.status_code if e.response is not None else "?"
            detail = ""
            try:
                detail = e.response.json().get("error", "") if e.response is not None else ""
            except Exception:
                pass
            # Friendlier message for quota / rate-limit errors
            if status == 429 or (detail and "exceeded" in detail.lower()):
                msg = f"Apify free-tier quota exceeded. {detail}"
            else:
                msg = f"Apify API returned HTTP {status}"
                if detail:
                    msg += f": {detail}"
            EventService.log_error("apify", "fetch_failed", msg)
            if force_new:
                return {
                    "leads": [], "source": "error", "count": 0, "duplicates": 0,
                    "error": msg,
                }
            return cls._fallback_cache(filters)
        except Exception as e:
            EventService.log_error("apify", "fetch_failed", str(e))
            if force_new:
                return {
                    "leads": [], "source": "error", "count": 0, "duplicates": 0,
                    "error": str(e),
                }
            return cls._fallback_cache(filters)

        # ── Success path: normalize and dedupe the Apify leads ──
        normalized = []
        for raw in raw_leads:
            lead = cls._normalize_lead(raw, "apify")
            if business_id:
                lead["business_id"] = business_id
            normalized.append(lead)

        new_leads, dupes = cls._dedupe_and_insert(normalized)

        return {
            "leads": new_leads,
            "source": source,
            "count": len(new_leads),
            "duplicates": len(dupes),
        }

    @classmethod
    def _fallback_cache(cls, filters: dict) -> dict:
        """Fall back to existing leads in the store, applying basic filters."""
        raw_leads = leads_store.read_all()
        if filters.get("personCountry") or filters.get("seniority"):
            filtered = []
            for lead in raw_leads:
                match = True
                if filters.get("personCountry"):
                    countries = [c.lower() for c in filters["personCountry"]]
                    if lead.get("country", "").lower() not in countries:
                        match = False
                if filters.get("seniority"):
                    seniorities = [s.lower() for s in filters["seniority"]]
                    if lead.get("seniority", "").lower() not in seniorities:
                        match = False
                if match:
                    filtered.append(lead)
            raw_leads = filtered
        return {"leads": raw_leads, "source": "cache", "count": len(raw_leads), "duplicates": 0}

    @classmethod
    def import_csv(cls, file_content: str, business_id: str = "") -> dict:
        """Import leads from CSV content string."""
        reader = csv.DictReader(io.StringIO(file_content))
        raw_leads = list(reader)

        normalized = []
        for raw in raw_leads:
            lead = cls._normalize_lead(raw, "csv_import")
            if business_id:
                lead["business_id"] = business_id
            normalized.append(lead)

        new_leads, dupes = cls._dedupe_and_insert(normalized)

        return {
            "imported": len(new_leads),
            "duplicates": len(dupes),
            "duplicate_rows": dupes,
        }

    @classmethod
    def _dedupe_and_insert(cls, leads: list[dict]) -> tuple[list[dict], list[dict]]:
        """Check for duplicates and insert new leads. Returns (new, dupes)."""
        existing = leads_store.read_all()

        # Build lookup sets
        existing_emails = {r.get("email", "").lower() for r in existing if r.get("email")}
        existing_linkedin = {r.get("linkedin_url", "").lower() for r in existing if r.get("linkedin_url")}
        existing_domain_name = set()
        for r in existing:
            domain = cls._normalize_domain(r.get("org_website", ""))
            name = r.get("full_name", "").lower().strip()
            if domain and name:
                existing_domain_name.add(f"{domain}|{name}")

        new_leads = []
        dupes = []

        for lead in leads:
            is_dupe = False
            email = lead.get("email", "").lower()
            linkedin = lead.get("linkedin_url", "").lower()
            domain = cls._normalize_domain(lead.get("org_website", ""))
            name = lead.get("full_name", "").lower().strip()

            if email and email in existing_emails:
                is_dupe = True
            elif linkedin and linkedin in existing_linkedin:
                is_dupe = True
            elif domain and name and f"{domain}|{name}" in existing_domain_name:
                is_dupe = True

            if is_dupe:
                dupes.append(lead)
            else:
                new_leads.append(lead)
                # Add to lookup sets to catch dupes within the batch
                if email:
                    existing_emails.add(email)
                if linkedin:
                    existing_linkedin.add(linkedin)
                if domain and name:
                    existing_domain_name.add(f"{domain}|{name}")

        # Insert new leads
        if new_leads:
            leads_store.append_many(new_leads)
            for lead in new_leads:
                EventService.log("lead", lead.get("id", ""), "lead.created",
                                 {"source": lead.get("source"), "email": lead.get("email")})

        return new_leads, dupes

    @staticmethod
    def get_all_leads(filters=None, search=None, sort_by=None,
                      sort_desc=False, page=1, per_page=50) -> dict:
        """Get leads with filtering, search, sort, pagination."""
        return leads_store.read_filtered(
            filters=filters,
            search=search,
            search_fields=["full_name", "email", "org_name", "position", "country"],
            sort_by=sort_by,
            sort_desc=sort_desc,
            page=page,
            per_page=per_page,
        )

    @staticmethod
    def get_lead(lead_id: str) -> dict | None:
        return leads_store.read_one(lead_id)

    @staticmethod
    def update_lead(lead_id: str, fields: dict) -> dict | None:
        # Recompute score if relevant fields changed
        lead = leads_store.read_one(lead_id)
        if lead:
            merged = {**lead, **fields}
            fields["score"] = str(LeadService.compute_score(merged))
        result = leads_store.update(lead_id, fields)
        if result:
            EventService.log("lead", lead_id, "lead.updated", {"fields": list(fields.keys())})
        return result

    @staticmethod
    def delete_leads(lead_ids: list[str]) -> int:
        count = leads_store.delete_many(lead_ids)
        for lid in lead_ids:
            EventService.log("lead", lid, "lead.deleted")
        return count

    @staticmethod
    def add_lead_manually(data: dict) -> dict:
        """Add a single lead manually."""
        data["source"] = "manual"
        data["status"] = data.get("status", "new")
        data["score"] = str(LeadService.compute_score(data))
        data.setdefault("enrichment_status", "")
        lead = leads_store.append(data)
        EventService.log("lead", lead["id"], "lead.created", {"source": "manual"})
        return lead

    @staticmethod
    def export_csv() -> str:
        """Export all leads as CSV string."""
        rows = leads_store.read_all()
        if not rows:
            return ""
        from services.schemas import LEADS_MASTER_HEADERS
        buf = io.StringIO()
        writer = csv.DictWriter(buf, fieldnames=LEADS_MASTER_HEADERS, extrasaction="ignore")
        writer.writeheader()
        writer.writerows(rows)
        return buf.getvalue()

    # ── Auto-Enrichment Pipeline (Phase 3) ──

    @classmethod
    def auto_enrich(cls, lead_id: str) -> dict:
        """
        Full enrichment pipeline:
        1. LinkedIn scrape (if URL exists) -> save as block
        2. Website fetch via Jina (if org_website exists) -> save as block
        3. AI analysis -> generate multiple typed blocks
        """
        from services.linkedin_service import LinkedInService
        from services.jina_service import JinaService
        from services.block_service import BlockService
        from services.ai_service import AIService

        lead = leads_store.read_one(lead_id)
        if not lead:
            return {"error": "Lead not found", "steps_completed": []}

        steps_completed = []

        # Update enrichment status
        leads_store.update(lead_id, {"enrichment_status": "in_progress"})

        # Step 1: LinkedIn scrape
        if lead.get("linkedin_url"):
            try:
                result = LinkedInService.enrich_lead(lead_id)
                if result.get("success"):
                    steps_completed.append("LinkedIn")
            except Exception as e:
                EventService.log_error("enrichment", "linkedin_failed", str(e),
                                       context={"lead_id": lead_id})

        # Step 2: Website fetch via Jina
        if lead.get("org_website"):
            try:
                result = JinaService.enrich_lead_website(lead_id)
                if not result.startswith("["):
                    steps_completed.append("Website")
            except Exception as e:
                EventService.log_error("enrichment", "jina_failed", str(e),
                                       context={"lead_id": lead_id})

        # Step 3: AI deep analysis
        try:
            blocks = BlockService.get_blocks(lead_id)
            # Refresh lead data (may have been updated by enrichment)
            lead = leads_store.read_one(lead_id)

            analysis = AIService.analyze_lead_deep(lead, blocks)

            # Create blocks from analysis
            if analysis.get("company_summary"):
                BlockService.add_block(
                    lead_id, "ai_company_summary", "Company Summary",
                    analysis["company_summary"], "ai_analysis"
                )

            if analysis.get("pain_points"):
                pain_text = "\n".join(f"• {p}" for p in analysis["pain_points"])
                BlockService.add_block(
                    lead_id, "ai_pain_points", "Key Pain Points",
                    pain_text, "ai_analysis"
                )

            if analysis.get("recommended_approach"):
                BlockService.add_block(
                    lead_id, "ai_approach", "Recommended Approach",
                    analysis["recommended_approach"], "ai_analysis"
                )

            if analysis.get("personalization_hooks"):
                hooks_text = "\n".join(f"• {h}" for h in analysis["personalization_hooks"])
                BlockService.add_block(
                    lead_id, "ai_hooks", "Personalization Hooks",
                    hooks_text, "ai_analysis"
                )

            # Update lead score from AI
            if analysis.get("lead_score"):
                leads_store.update(lead_id, {
                    "score": str(analysis["lead_score"]),
                })

            steps_completed.append("AI Analysis")

        except Exception as e:
            EventService.log_error("enrichment", "ai_analysis_failed", str(e),
                                   context={"lead_id": lead_id})

        # Mark enrichment complete
        from datetime import datetime, timezone
        leads_store.update(lead_id, {
            "enrichment_status": "complete",
            "last_enriched_at": datetime.now(timezone.utc).isoformat(),
        })

        EventService.log("lead", lead_id, "lead.enriched",
                         {"steps": steps_completed})

        return {"steps_completed": steps_completed}

    @classmethod
    def ai_score_lead(cls, lead_id: str) -> dict:
        """AI-powered lead scoring (replaces rule-based)."""
        from services.block_service import BlockService
        from services.ai_service import AIService

        lead = leads_store.read_one(lead_id)
        if not lead:
            return {"error": "Lead not found"}

        blocks = BlockService.get_blocks(lead_id)
        result = AIService.score_lead(lead, blocks)

        # Update lead score
        if result.get("score"):
            leads_store.update(lead_id, {"score": str(result["score"])})

        return result
