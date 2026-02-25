"""
Campaign Service — Campaign CRUD, step management, lead enrollment, draft generation.
"""

import re
from services.schemas import (
    campaigns_store, campaign_steps_store, campaign_leads_store,
    templates_store, drafts_store, leads_store,
)
from services.event_service import EventService


class CampaignService:
    """Campaign management."""

    @staticmethod
    def get_all_campaigns(filters=None, page=1, per_page=50) -> dict:
        return campaigns_store.read_filtered(filters=filters, page=page, per_page=per_page)

    @staticmethod
    def get_campaign(campaign_id: str) -> dict | None:
        return campaigns_store.read_one(campaign_id)

    @staticmethod
    def create_campaign(data: dict) -> dict:
        data.setdefault("status", "draft")
        data.setdefault("sender_name", "TechRealm")
        data.setdefault("sender_email", "noreply@techrealm.online")
        data.setdefault("leads_count", "0")
        data.setdefault("drafted_count", "0")
        data.setdefault("approved_count", "0")
        data.setdefault("sent_count", "0")
        data.setdefault("failed_count", "0")
        campaign = campaigns_store.append(data)
        EventService.log("campaign", campaign["id"], "campaign.created",
                         {"name": data.get("name")})
        return campaign

    @staticmethod
    def update_campaign(campaign_id: str, data: dict) -> dict | None:
        old = campaigns_store.read_one(campaign_id)
        result = campaigns_store.update(campaign_id, data)
        if result and old and data.get("status") and data["status"] != old.get("status"):
            EventService.log("campaign", campaign_id, "campaign.status_changed",
                             {"old": old.get("status"), "new": data["status"]})
        return result

    @staticmethod
    def delete_campaign(campaign_id: str) -> bool:
        return campaigns_store.delete(campaign_id)

    # ── Steps ──

    @staticmethod
    def get_steps(campaign_id: str) -> list[dict]:
        all_steps = campaign_steps_store.read_all()
        steps = [s for s in all_steps if s.get("campaign_id") == campaign_id]
        steps.sort(key=lambda s: int(s.get("step_number", "0")))
        return steps

    @staticmethod
    def add_step(campaign_id: str, data: dict) -> dict:
        existing = CampaignService.get_steps(campaign_id)
        max_step = max((int(s.get("step_number", "0")) for s in existing), default=0)
        data["campaign_id"] = campaign_id
        data["step_number"] = str(max_step + 1)
        data.setdefault("status", "active")
        data.setdefault("delay_days", "0")
        data.setdefault("delay_hours", "0")
        return campaign_steps_store.append(data)

    @staticmethod
    def update_step(step_id: str, data: dict) -> dict | None:
        return campaign_steps_store.update(step_id, data)

    @staticmethod
    def delete_step(step_id: str) -> bool:
        return campaign_steps_store.delete(step_id)

    # ── Lead enrollment ──

    @staticmethod
    def get_enrolled_leads(campaign_id: str) -> list[dict]:
        all_cl = campaign_leads_store.read_all()
        enrolled = [cl for cl in all_cl if cl.get("campaign_id") == campaign_id]
        # Enrich with lead data
        for cl in enrolled:
            lead = leads_store.read_one(cl.get("lead_id", ""))
            if lead:
                cl["lead"] = lead
        return enrolled

    @staticmethod
    def add_leads(campaign_id: str, lead_ids: list[str]) -> dict:
        existing = campaign_leads_store.read_all()
        existing_lead_ids = {cl.get("lead_id") for cl in existing
                            if cl.get("campaign_id") == campaign_id}

        new_entries = []
        skipped = 0
        for lid in lead_ids:
            if lid in existing_lead_ids:
                skipped += 1
                continue
            new_entries.append({
                "campaign_id": campaign_id,
                "lead_id": lid,
                "current_step": "0",
                "status": "enrolled",
                "enrolled_at": "",
            })

        if new_entries:
            campaign_leads_store.append_many(new_entries)
            # Update campaign leads_count
            total = len(existing_lead_ids) + len(new_entries)
            campaigns_store.update(campaign_id, {"leads_count": str(total)})
            EventService.log("campaign", campaign_id, "campaign.leads_enrolled",
                             {"count": len(new_entries)})

        return {"enrolled": len(new_entries), "skipped": skipped}

    @staticmethod
    def remove_leads(campaign_id: str, lead_ids: list[str]) -> int:
        all_cl = campaign_leads_store.read_all()
        ids_to_remove = [cl["id"] for cl in all_cl
                         if cl.get("campaign_id") == campaign_id
                         and cl.get("lead_id") in lead_ids]
        return campaign_leads_store.delete_many(ids_to_remove)

    # ── Draft generation ──

    @staticmethod
    def generate_drafts(campaign_id: str) -> dict:
        """Generate drafts for all enrolled leads x all steps."""
        campaign = campaigns_store.read_one(campaign_id)
        if not campaign:
            return {"error": "Campaign not found"}

        steps = CampaignService.get_steps(campaign_id)
        enrolled = CampaignService.get_enrolled_leads(campaign_id)

        existing_drafts = drafts_store.read_all()
        existing_keys = {
            f"{d.get('lead_id')}|{d.get('campaign_step_id')}"
            for d in existing_drafts
            if d.get("campaign_id") == campaign_id
        }

        new_drafts = []
        for step in steps:
            template = templates_store.read_one(step.get("template_id", ""))
            if not template:
                continue

            for cl in enrolled:
                lead = cl.get("lead", {})
                if not lead:
                    lead = leads_store.read_one(cl.get("lead_id", "")) or {}

                key = f"{cl.get('lead_id')}|{step.get('id')}"
                if key in existing_keys:
                    continue

                # Render template
                subject = CampaignService._render_template(
                    step.get("subject_override") or template.get("subject", ""),
                    lead
                )
                html_body = CampaignService._render_template(
                    template.get("html_body", ""), lead
                )
                text_body = CampaignService._render_template(
                    template.get("text_body", ""), lead
                )

                new_drafts.append({
                    "lead_id": cl.get("lead_id"),
                    "campaign_id": campaign_id,
                    "campaign_step_id": step.get("id"),
                    "template_id": step.get("template_id"),
                    "sender_name": campaign.get("sender_name", "TechRealm"),
                    "sender_email": campaign.get("sender_email", "noreply@techrealm.online"),
                    "to_email": lead.get("email", ""),
                    "to_name": lead.get("full_name", ""),
                    "subject": subject,
                    "html_body": html_body,
                    "text_body": text_body,
                    "status": "pending",
                    "reviewed_by": "",
                    "review_note": "",
                })

        if new_drafts:
            drafts_store.append_many(new_drafts)
            campaigns_store.update(campaign_id, {
                "drafted_count": str(int(campaign.get("drafted_count", "0")) + len(new_drafts))
            })

        return {"generated": len(new_drafts)}

    @staticmethod
    def _render_template(template_str: str, lead: dict) -> str:
        """Replace {{variable}} placeholders with lead data."""
        def replacer(match):
            var_name = match.group(1).strip()
            return lead.get(var_name, "")
        return re.sub(r"\{\{(\w+)\}\}", replacer, template_str)

    @staticmethod
    def get_campaign_stats(campaign_id: str) -> dict:
        """Get aggregated stats for a campaign."""
        all_drafts = drafts_store.read_all()
        campaign_drafts = [d for d in all_drafts if d.get("campaign_id") == campaign_id]

        stats = {
            "total_drafts": len(campaign_drafts),
            "pending": sum(1 for d in campaign_drafts if d.get("status") == "pending"),
            "approved": sum(1 for d in campaign_drafts if d.get("status") == "approved"),
            "rejected": sum(1 for d in campaign_drafts if d.get("status") == "rejected"),
            "sent": sum(1 for d in campaign_drafts if d.get("status") == "sent"),
            "failed": sum(1 for d in campaign_drafts if d.get("status") == "failed"),
        }
        return stats

