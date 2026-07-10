"""
Analytics Service — Aggregate outreach metrics from the CSV stores.

Everything here is derived on the fly from the same flat-file stores the rest
of the app writes to, so there's nothing extra to persist and no external call
to make. All figures are scoped to a single business when a business_id is
passed, matching how the dashboard already slices its data.
"""

from datetime import datetime, timedelta, timezone

from services.schemas import (
    leads_store, drafts_store, campaigns_store, sent_emails_store,
)


class AnalyticsService:
    """Read-only reporting layer over the lead / draft / campaign stores."""

    # Score buckets used across the distribution chart (low → high).
    SCORE_BUCKETS = [
        ("0-24", 0, 24),
        ("25-49", 25, 49),
        ("50-74", 50, 74),
        ("75-100", 75, 100),
    ]

    @staticmethod
    def _scoped(rows: list[dict], business_id: str) -> list[dict]:
        """Filter store rows down to one business (no-op when unscoped)."""
        if not business_id:
            return rows
        return [r for r in rows if r.get("business_id") == business_id]

    @staticmethod
    def _count_by(rows: list[dict], field: str, top: int | None = None) -> list[dict]:
        """
        Group rows by a field and return [{label, count}] sorted by count desc.
        Blank values are bucketed under "—" so the totals always add up.
        """
        counts: dict[str, int] = {}
        for r in rows:
            key = (r.get(field) or "").strip() or "—"
            counts[key] = counts.get(key, 0) + 1
        ordered = sorted(counts.items(), key=lambda kv: (-kv[1], kv[0].lower()))
        if top is not None:
            ordered = ordered[:top]
        return [{"label": label, "count": count} for label, count in ordered]

    @classmethod
    def build_summary(cls, business_id: str = "") -> dict:
        """
        Compute the full analytics payload for the given business.

        Returns a JSON-serializable dict consumed by both the /analytics page
        and the /api/analytics/summary endpoint.
        """
        leads = cls._scoped(leads_store.read_all(), business_id)
        drafts = cls._scoped(drafts_store.read_all(), business_id)
        campaigns = cls._scoped(campaigns_store.read_all(), business_id)
        sent = cls._scoped(sent_emails_store.read_all(), business_id)

        # ── Headline totals ──
        total_leads = len(leads)
        enriched = sum(1 for l in leads if l.get("enrichment_status") == "complete")
        with_email = sum(1 for l in leads if (l.get("email") or "").strip())

        # ── Score distribution (rule/AI score is stored as a string) ──
        score_dist = []
        for label, lo, hi in cls.SCORE_BUCKETS:
            n = 0
            for l in leads:
                try:
                    val = int(float(l.get("score") or 0))
                except (TypeError, ValueError):
                    val = 0
                if lo <= val <= hi:
                    n += 1
            score_dist.append({"label": label, "count": n})

        # ── Email funnel (pending → approved → sent / failed) ──
        pending = sum(1 for d in drafts if d.get("status") == "pending")
        approved = sum(1 for d in drafts if d.get("status") == "approved")
        rejected = sum(1 for d in drafts if d.get("status") == "rejected")
        sent_ok = sum(1 for s in sent if s.get("status") in ("sent", "success"))
        sent_failed = sum(1 for s in sent if s.get("status") == "failed")

        # ── Sends over the trailing 14 days (oldest → newest) ──
        today = datetime.now(timezone.utc).date()
        window = [today - timedelta(days=i) for i in range(13, -1, -1)]
        by_day = {d.isoformat(): 0 for d in window}
        for s in sent:
            day = (s.get("sent_at") or s.get("created_at") or "")[:10]
            if day in by_day:
                by_day[day] += 1
        sends_timeline = [{"date": d.isoformat(), "count": by_day[d.isoformat()]}
                          for d in window]

        # ── Per-campaign performance snapshot ──
        campaign_perf = []
        for c in campaigns:
            def _int(field):
                try:
                    return int(float(c.get(field) or 0))
                except (TypeError, ValueError):
                    return 0
            campaign_perf.append({
                "id": c.get("id", ""),
                "name": c.get("name") or "Untitled campaign",
                "status": c.get("status") or "draft",
                "leads": _int("leads_count"),
                "sent": _int("sent_count"),
                "failed": _int("failed_count"),
            })
        campaign_perf.sort(key=lambda c: c["sent"], reverse=True)

        return {
            "totals": {
                "leads": total_leads,
                "enriched": enriched,
                "with_email": with_email,
                "campaigns": len(campaigns),
                "sent": sent_ok,
            },
            "coverage": {
                "enriched_pct": round(enriched / total_leads * 100) if total_leads else 0,
                "email_pct": round(with_email / total_leads * 100) if total_leads else 0,
            },
            "leads_by_status": cls._count_by(leads, "status"),
            "leads_by_source": cls._count_by(leads, "source"),
            "leads_by_seniority": cls._count_by(leads, "seniority", top=8),
            "leads_by_country": cls._count_by(leads, "country", top=8),
            "score_distribution": score_dist,
            "email_funnel": {
                "pending": pending,
                "approved": approved,
                "rejected": rejected,
                "sent": sent_ok,
                "failed": sent_failed,
            },
            "sends_timeline": sends_timeline,
            "campaign_performance": campaign_perf,
            "generated_at": datetime.now(timezone.utc).isoformat(),
        }
