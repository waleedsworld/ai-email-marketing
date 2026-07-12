"""
AI Based Email Marketing — Main Flask Application
========================================
Multi-business B2B outreach platform with AI-powered email design,
lead enrichment, and campaign automation.
"""

import json
import os
import sys
import csv
import io
import uuid
from datetime import datetime, timezone

from flask import (
    Flask, render_template, request, jsonify, redirect, url_for,
    Response, flash, send_file, session, g,
)
from dotenv import load_dotenv

load_dotenv()

# Ensure project root is on path
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from services.lead_service import LeadService
from services.block_service import BlockService
from services.campaign_service import CampaignService
from services.email_service import EmailService
from services.template_service import TemplateService
from services.linkedin_service import LinkedInService
from services.ai_service import AIService
from services.jina_service import JinaService
from services.event_service import EventService
from services.ab_service import ABService, EVENT_EXPOSURE, EVENT_CONVERSION
from services.business_service import BusinessService
from services.analytics_service import AnalyticsService
from services.schemas import (
    leads_store, drafts_store, campaigns_store, sent_emails_store,
    templates_store, events_store, blocks_store, businesses_store,
    template_blocks_store, ai_prompts_store, media_assets_store,
)

app = Flask(__name__)
app.secret_key = os.getenv("FLASK_SECRET_KEY", "nexus-outreach-secret-key-2026")

DATA_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "data")
SETTINGS_PATH = os.path.join(DATA_DIR, "settings.json")
UPLOADS_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "static", "uploads")
os.makedirs(UPLOADS_DIR, exist_ok=True)

ALLOWED_EXTENSIONS = {"png", "jpg", "jpeg", "gif", "svg", "webp", "ico", "bmp"}
MAX_FILE_SIZE = 5 * 1024 * 1024  # 5 MB


def _load_settings() -> dict:
    try:
        with open(SETTINGS_PATH, "r") as f:
            return json.load(f)
    except (FileNotFoundError, json.JSONDecodeError):
        return {}


def _save_settings(settings: dict):
    os.makedirs(DATA_DIR, exist_ok=True)
    with open(SETTINGS_PATH, "w") as f:
        json.dump(settings, f, indent=4)


# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
#  Business middleware — set g.business_id
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
@app.before_request
def set_ab_visitor():
    """Assign a stable anonymous visitor id used for A/B bucketing."""
    visitor_id = session.get("ab_visitor_id")
    if not visitor_id:
        visitor_id = uuid.uuid4().hex
        session["ab_visitor_id"] = visitor_id
    g.ab_visitor_id = visitor_id


@app.before_request
def set_current_business():
    """Load current business from session into g for every request."""
    g.business_id = session.get("current_business_id", "")
    g.business = None
    if g.business_id:
        g.business = businesses_store.read_one(g.business_id)
    # If no business selected, try to pick the first one
    if not g.business:
        all_biz = businesses_store.read_all()
        if all_biz:
            g.business = all_biz[0]
            g.business_id = g.business["id"]
            session["current_business_id"] = g.business_id


# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
#  Context processors
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
@app.context_processor
def inject_globals():
    """Inject global data into all templates."""
    pending_drafts = drafts_store.count({"status": "pending"})
    approved_drafts = drafts_store.count({"status": "approved"})
    all_businesses = businesses_store.read_all()
    return {
        "pending_drafts_count": pending_drafts,
        "approved_drafts_count": approved_drafts,
        "settings": _load_settings(),
        "current_business": getattr(g, "business", None),
        "current_business_id": getattr(g, "business_id", ""),
        "all_businesses": all_businesses,
    }


# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
#  A/B testing harness
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
@app.template_global()
def ab_variant(experiment_key, variants, weights=None):
    """Return the variant for the current visitor and log a first exposure.

    Usage in a template:

        {% set cta = ab_variant('signup_cta', ['Get started', 'Try it free']) %}
        <button data-ab-goal="signup_cta">{{ cta }}</button>

    Assignment is deterministic and sticky per visitor. The exposure is
    recorded only once per (experiment, variant) per session, so calling
    this on every render stays cheap.
    """
    visitor_id = getattr(g, "ab_visitor_id", "") or ""
    variant = ABService.assign(visitor_id, experiment_key, list(variants), weights)

    seen = session.get("ab_exposed", [])
    token = f"{experiment_key}:{variant}"
    if token not in seen:
        try:
            ABService.track(
                experiment_key, variant, EVENT_EXPOSURE,
                visitor_id=visitor_id,
                business_id=getattr(g, "business_id", ""),
            )
        except Exception:
            # Telemetry must never break page rendering.
            pass
        seen.append(token)
        session["ab_exposed"] = seen
        session.modified = True
    return variant


@app.route("/ab/track", methods=["POST"])
def ab_track():
    """Event hook — record a conversion (or custom) event for an experiment."""
    payload = request.get_json(silent=True) or request.form.to_dict()
    experiment_key = (payload.get("experiment") or "").strip()
    variant = (payload.get("variant") or "").strip()
    if not experiment_key or not variant:
        return jsonify({"error": "experiment and variant are required"}), 400

    event_type = (payload.get("event") or EVENT_CONVERSION).strip()
    metadata = payload.get("metadata")
    if isinstance(metadata, str):
        try:
            metadata = json.loads(metadata)
        except (ValueError, TypeError):
            metadata = {"note": metadata}

    ABService.track(
        experiment_key, variant, event_type,
        visitor_id=getattr(g, "ab_visitor_id", ""),
        business_id=getattr(g, "business_id", ""),
        metadata=metadata if isinstance(metadata, dict) else None,
    )
    return ("", 204)


@app.route("/ab/results", methods=["GET"])
def ab_results():
    """Aggregated experiment results (exposures, conversions, rate) as JSON."""
    experiment_key = request.args.get("experiment") or None
    scope_business = request.args.get("business_id")
    if scope_business == "":
        scope_business = None
    return jsonify({"results": ABService.results(experiment_key, scope_business)})


# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
#  Businesses
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
@app.route("/businesses")
def businesses_list():
    result = BusinessService.get_all_businesses()
    return render_template("pages/businesses.html", **result)


@app.route("/businesses/new", methods=["GET", "POST"])
def business_new():
    if request.method == "POST":
        url = request.form.get("website_url", "")
        if url:
            # AI-powered signup from URL
            extracted = BusinessService.signup_from_url(url)
            return render_template("pages/business_signup_review.html",
                                   extracted=extracted)
        else:
            # Manual creation
            data = {k: v for k, v in request.form.items() if v}
            biz = BusinessService.create_business(data)
            session["current_business_id"] = biz["id"]
            flash(f"Business '{biz.get('name', '')}' created.", "success")
            return redirect(url_for("business_detail", business_id=biz["id"]))
    return render_template("pages/business_new.html")


@app.route("/businesses/confirm-signup", methods=["POST"])
def business_confirm_signup():
    data = {k: v for k, v in request.form.items() if v}
    biz = BusinessService.confirm_signup(data)
    session["current_business_id"] = biz["id"]
    flash(f"Business '{biz.get('name', '')}' created successfully!", "success")
    return redirect(url_for("business_detail", business_id=biz["id"]))


@app.route("/businesses/<business_id>")
def business_detail(business_id):
    biz = BusinessService.get_business(business_id)
    if not biz:
        flash("Business not found.", "error")
        return redirect(url_for("businesses_list"))

    stats = BusinessService.get_business_stats(business_id)
    assets = BusinessService.get_assets(business_id)
    return render_template("pages/business_detail.html",
                           business=biz, stats=stats, assets=assets)


@app.route("/businesses/<business_id>/edit", methods=["POST"])
def business_edit(business_id):
    data = {k: v for k, v in request.form.items() if k != "id"}
    BusinessService.update_business(business_id, data)
    flash("Business updated.", "success")
    return redirect(url_for("business_detail", business_id=business_id))


@app.route("/businesses/<business_id>/delete", methods=["POST"])
def business_delete(business_id):
    BusinessService.delete_business(business_id)
    if session.get("current_business_id") == business_id:
        session.pop("current_business_id", None)
    flash("Business deleted.", "success")
    return redirect(url_for("businesses_list"))


@app.route("/businesses/switch/<business_id>", methods=["POST"])
def business_switch(business_id):
    """Switch the active business."""
    biz = BusinessService.get_business(business_id)
    if biz:
        session["current_business_id"] = business_id
        flash(f"Switched to {biz.get('name', 'business')}.", "success")
    return redirect(request.referrer or url_for("dashboard"))


# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
#  Dashboard
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
@app.route("/")
def dashboard():
    biz_id = getattr(g, "business_id", "")

    # Filter by business if one is selected
    all_leads = leads_store.read_all()
    if biz_id:
        all_leads = [l for l in all_leads if l.get("business_id") == biz_id]
    total_leads = len(all_leads)

    all_sent = sent_emails_store.read_all()
    if biz_id:
        all_sent = [s for s in all_sent if s.get("business_id") == biz_id]
    total_sent = len(all_sent)
    today = datetime.now(timezone.utc).date().isoformat()
    sent_today = len([e for e in all_sent
                      if e.get("sent_at", "")[:10] == today]) if total_sent else 0

    all_campaigns = campaigns_store.read_all()
    if biz_id:
        all_campaigns = [c for c in all_campaigns if c.get("business_id") == biz_id]
    active_campaigns = sum(1 for c in all_campaigns if c.get("status") == "active")

    all_drafts = drafts_store.read_all()
    if biz_id:
        all_drafts = [d for d in all_drafts if d.get("business_id") == biz_id]
    pending_drafts = sum(1 for d in all_drafts if d.get("status") == "pending")
    approved_queue = sum(1 for d in all_drafts if d.get("status") == "approved")

    recent_events = EventService.get_recent(limit=15)

    # AI Smart Suggestions
    ai_suggestions = []
    settings = _load_settings()
    if settings.get("ai_features", True):
        leads_no_email = sum(1 for l in all_leads if not l.get("email"))
        unenriched = sum(1 for l in all_leads if l.get("enrichment_status", "") != "complete")
        if approved_queue > 0:
            ai_suggestions.append({
                "message": f"{approved_queue} approved drafts are ready to send.",
                "link": "/outbox", "action": "Send Now",
                "icon": "solar:inbox-out-linear", "color": "emerald",
            })
        if pending_drafts > 0:
            ai_suggestions.append({
                "message": f"{pending_drafts} drafts are waiting for review.",
                "link": "/drafts", "action": "Review Drafts",
                "icon": "solar:document-text-linear", "color": "amber",
            })
        if unenriched > 0:
            ai_suggestions.append({
                "message": f"{unenriched} leads haven't been enriched yet. AI can analyze them.",
                "link": "/leads?status=new", "action": "Enrich Leads",
                "icon": "solar:magic-stick-linear", "color": "violet",
            })
        if leads_no_email > 0:
            ai_suggestions.append({
                "message": f"{leads_no_email} leads have no email address.",
                "link": "/leads?status=new", "action": "View Leads",
                "icon": "solar:danger-triangle-linear", "color": "red",
            })

    # Legacy NBA for backward compat
    nba = ai_suggestions[0] if ai_suggestions else None

    return render_template("pages/dashboard.html",
                           total_leads=total_leads,
                           total_sent=total_sent,
                           sent_today=sent_today,
                           active_campaigns=active_campaigns,
                           pending_drafts=pending_drafts,
                           approved_queue=approved_queue,
                           recent_events=recent_events,
                           nba=nba,
                           ai_suggestions=ai_suggestions)


# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
#  Analytics / Insights
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
@app.route("/analytics")
def analytics():
    """Aggregate insights across leads, drafts, campaigns, and sends."""
    summary = AnalyticsService.build_summary(getattr(g, "business_id", ""))
    return render_template("pages/analytics.html", a=summary)


# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
#  Leads
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
@app.route("/leads")
def leads_list():
    page = request.args.get("page", 1, type=int)
    per_page = request.args.get("per_page", 50, type=int)
    search = request.args.get("q", "")
    status = request.args.get("status", "")
    seniority = request.args.get("seniority", "")
    country = request.args.get("country", "")
    source = request.args.get("source", "")
    sort_by = request.args.get("sort", "created_at")
    sort_desc = request.args.get("order", "desc") == "desc"

    filters = {}
    if g.business_id:
        filters["business_id"] = g.business_id
    if status:
        filters["status"] = status
    if seniority:
        filters["seniority"] = seniority
    if country:
        filters["country"] = country
    if source:
        filters["source"] = source

    result = LeadService.get_all_leads(
        filters=filters, search=search, sort_by=sort_by,
        sort_desc=sort_desc, page=page, per_page=per_page,
    )

    if request.headers.get("HX-Request"):
        return render_template("partials/leads_table.html", **result)

    return render_template("pages/leads.html", **result, search=search,
                           status=status, seniority=seniority, country=country, source=source)


@app.route("/leads/new", methods=["GET", "POST"])
def lead_new():
    if request.method == "POST":
        data = {k: v for k, v in request.form.items() if v}
        if g.business_id:
            data["business_id"] = g.business_id
        lead = LeadService.add_lead_manually(data)
        flash(f"Lead '{lead.get('full_name', '')}' created.", "success")
        return redirect(url_for("leads_list"))
    return render_template("pages/lead_form.html", lead=None)


@app.route("/leads/<lead_id>")
def lead_detail(lead_id):
    lead = LeadService.get_lead(lead_id)
    if not lead:
        flash("Lead not found.", "error")
        return redirect(url_for("leads_list"))

    blocks = BlockService.get_blocks(lead_id)
    events = EventService.get_for_entity("lead", lead_id)

    # Get drafts/sent for this lead
    all_drafts = drafts_store.read_all()
    lead_drafts = [d for d in all_drafts if d.get("lead_id") == lead_id]
    all_sent = sent_emails_store.read_all()
    lead_sent = [s for s in all_sent if s.get("lead_id") == lead_id]

    # Get templates for email composition
    all_templates = templates_store.read_all()
    if g.business_id:
        all_templates = [t for t in all_templates if t.get("business_id") == g.business_id or not t.get("business_id")]

    tab = request.args.get("tab", "overview")

    return render_template("pages/lead_detail.html",
                           lead=lead, blocks=blocks, events=events,
                           lead_drafts=lead_drafts, lead_sent=lead_sent,
                           all_templates=all_templates, tab=tab)


@app.route("/leads/<lead_id>/edit", methods=["GET", "POST"])
def lead_edit(lead_id):
    lead = LeadService.get_lead(lead_id)
    if not lead:
        flash("Lead not found.", "error")
        return redirect(url_for("leads_list"))

    if request.method == "POST":
        data = {k: v for k, v in request.form.items() if k != "id"}
        LeadService.update_lead(lead_id, data)
        flash("Lead updated.", "success")
        return redirect(url_for("lead_detail", lead_id=lead_id))

    return render_template("pages/lead_form.html", lead=lead)


@app.route("/leads/<lead_id>/inline-edit", methods=["POST"])
def lead_inline_edit(lead_id):
    """HTMX inline edit handler."""
    field = request.form.get("field")
    value = request.form.get("value", "")
    if field:
        LeadService.update_lead(lead_id, {field: value})
    return "", 200


@app.route("/leads/delete", methods=["POST"])
def leads_delete():
    ids = request.form.getlist("lead_ids")
    if ids:
        count = LeadService.delete_leads(ids)
        flash(f"Deleted {count} lead(s).", "success")
    return redirect(url_for("leads_list"))


@app.route("/leads/import", methods=["POST"])
def leads_import():
    file = request.files.get("csv_file")
    if not file:
        flash("No file uploaded.", "error")
        return redirect(url_for("leads_list"))

    content = file.read().decode("utf-8")
    result = LeadService.import_csv(content, business_id=g.business_id)
    flash(f"Imported {result['imported']} leads. {result['duplicates']} duplicates skipped.", "success")
    return redirect(url_for("leads_list"))


@app.route("/leads/export")
def leads_export():
    csv_content = LeadService.export_csv()
    return Response(
        csv_content,
        mimetype="text/csv",
        headers={"Content-Disposition": "attachment; filename=leads_export.csv"},
    )


@app.route("/leads/fetch", methods=["POST"])
def leads_fetch():
    """Fetch leads from Apify with all available filters."""

    def _get_list(field_name):
        """Get a list from either multi-select (getlist) or comma-separated string."""
        values = request.form.getlist(field_name)
        if len(values) == 1 and "," in values[0]:
            return [v.strip() for v in values[0].split(",") if v.strip()]
        return [v.strip() for v in values if v.strip()]

    filters = {}

    # Person filters
    if request.form.get("first_name"):
        filters["firstName"] = request.form["first_name"]
    if request.form.get("last_name"):
        filters["lastName"] = request.form["last_name"]
    person_title = _get_list("person_title")
    if person_title:
        filters["personTitle"] = person_title
    seniority = _get_list("seniority")
    if seniority:
        filters["seniority"] = seniority
    functional = _get_list("functional")
    if functional:
        filters["functional"] = functional
    country = _get_list("country")
    if country:
        filters["personCountry"] = country
    person_state = _get_list("person_state")
    if person_state:
        filters["personState"] = person_state
    if request.form.get("contact_email_status"):
        filters["contactEmailStatus"] = request.form["contact_email_status"]

    # Company filters
    industry = _get_list("industry")
    if industry:
        filters["industry"] = industry
    industry_keywords = _get_list("industry_keywords")
    if industry_keywords:
        filters["industryKeywords"] = industry_keywords
    company_size = _get_list("company_size")
    if company_size:
        filters["companyEmployeeSize"] = company_size
    revenue = _get_list("revenue")
    if revenue:
        filters["revenue"] = revenue
    business_model = _get_list("business_model")
    if business_model:
        filters["businessModel"] = business_model
    company_domain = _get_list("company_domain")
    if company_domain:
        filters["companyDomain"] = company_domain
    company_country = _get_list("company_country")
    if company_country:
        filters["companyCountry"] = company_country
    company_state = _get_list("company_state")
    if company_state:
        filters["companyState"] = company_state

    # Funding filters
    funding_type = _get_list("funding_type")
    if funding_type:
        filters["fundingType"] = funding_type
    if request.form.get("funding_from_date"):
        filters["fundingFromDate"] = request.form["funding_from_date"]
    if request.form.get("funding_to_date"):
        filters["fundingToDate"] = request.form["funding_to_date"]

    # Results count
    if request.form.get("total"):
        filters["totalResults"] = int(request.form["total"])

    filters["includeEmails"] = True

    # Force fresh fetch toggle — never fall back to cache
    force_new = bool(request.form.get("force_new"))

    result = LeadService.fetch_leads(filters, business_id=g.business_id or "", force_new=force_new)
    source = result.get("source", "unknown")
    count = result.get("count", 0)
    dupes = result.get("duplicates", 0)
    error = result.get("error", "")

    # Return JSON for async JS fetch, or redirect for normal form submit
    if request.headers.get("X-Requested-With") == "XMLHttpRequest":
        return jsonify({
            "source": source,
            "count": count,
            "duplicates": dupes,
            "error": error,
        })

    if error:
        flash(f"Apify fetch failed: {error}", "error")
    else:
        flash(f"Fetched {count} leads from {source}. {dupes} duplicates skipped.", "success")
    return redirect(url_for("leads_list"))


@app.route("/leads/ai-filter", methods=["POST"])
def leads_ai_filter():
    """AI converts natural language to Apify filters."""
    description = request.form.get("description", "")
    if not description:
        return jsonify({"error": "Description is required"}), 400

    filters = AIService.natural_language_to_filters(description)
    return jsonify({"filters": filters})


# ── Lead Blocks ──
@app.route("/leads/<lead_id>/blocks/add", methods=["POST"])
def lead_add_block(lead_id):
    block_type = request.form.get("block_type", "note")
    title = request.form.get("title", "")
    content = request.form.get("content", "")
    BlockService.add_block(lead_id, block_type, title, content)
    flash("Block added.", "success")
    return redirect(url_for("lead_detail", lead_id=lead_id, tab="blocks"))


@app.route("/blocks/<block_id>/edit", methods=["POST"])
def block_edit(block_id):
    fields = {k: v for k, v in request.form.items() if k != "lead_id"}
    BlockService.update_block(block_id, fields)
    lead_id = request.form.get("lead_id", "")
    return redirect(url_for("lead_detail", lead_id=lead_id, tab="blocks"))


@app.route("/blocks/<block_id>/delete", methods=["POST"])
def block_delete(block_id):
    block = blocks_store.read_one(block_id)
    lead_id = block.get("lead_id", "") if block else ""
    BlockService.delete_block(block_id)
    flash("Block deleted.", "success")
    return redirect(url_for("lead_detail", lead_id=lead_id, tab="blocks"))


@app.route("/blocks/<block_id>/pin", methods=["POST"])
def block_pin(block_id):
    block = blocks_store.read_one(block_id)
    lead_id = block.get("lead_id", "") if block else ""
    BlockService.toggle_pin(block_id)
    return redirect(url_for("lead_detail", lead_id=lead_id, tab="blocks"))


# ── Lead Enrichment ──
def _is_ajax():
    return request.headers.get("X-Requested-With") == "XMLHttpRequest"


@app.route("/leads/<lead_id>/enrich/linkedin", methods=["POST"])
def lead_enrich_linkedin(lead_id):
    try:
        result = LinkedInService.enrich_lead(lead_id)
    except Exception as e:
        if _is_ajax():
            return jsonify({"error": str(e), "steps_completed": []}), 200
        flash(f"LinkedIn enrichment failed: {e}", "error")
        return redirect(url_for("lead_detail", lead_id=lead_id, tab="blocks"))

    if _is_ajax():
        if result.get("success"):
            return jsonify({"message": "LinkedIn enrichment complete.", "steps_completed": ["LinkedIn"]})
        return jsonify({"error": result.get("error", "Unknown error"), "steps_completed": []})

    if result.get("success"):
        flash("LinkedIn enrichment complete.", "success")
    else:
        flash(f"LinkedIn enrichment failed: {result.get('error', 'Unknown')}", "error")
    return redirect(url_for("lead_detail", lead_id=lead_id, tab="blocks"))


@app.route("/leads/<lead_id>/enrich/website", methods=["POST"])
def lead_enrich_website(lead_id):
    try:
        result = JinaService.enrich_lead_website(lead_id)
    except Exception as e:
        if _is_ajax():
            return jsonify({"error": str(e), "steps_completed": []}), 200
        flash(f"Website enrichment failed: {e}", "error")
        return redirect(url_for("lead_detail", lead_id=lead_id, tab="blocks"))

    success = not result.startswith("[") if isinstance(result, str) else True
    if _is_ajax():
        if success:
            return jsonify({"message": "Website enrichment complete.", "steps_completed": ["Website"]})
        return jsonify({"error": result, "steps_completed": []})

    if success:
        flash("Website enrichment complete.", "success")
    else:
        flash(f"Website enrichment: {result}", "error")
    return redirect(url_for("lead_detail", lead_id=lead_id, tab="blocks"))


@app.route("/leads/<lead_id>/enrich/ai", methods=["POST"])
def lead_enrich_ai(lead_id):
    lead = LeadService.get_lead(lead_id)
    if not lead:
        if _is_ajax():
            return jsonify({"error": "Lead not found.", "steps_completed": []})
        flash("Lead not found.", "error")
        return redirect(url_for("leads_list"))

    try:
        blocks = BlockService.get_blocks(lead_id)
        summary = AIService.generate_lead_summary(lead, blocks)
        BlockService.add_block(lead_id, "ai_summary", "AI Summary", summary, "kiro_chat")
    except Exception as e:
        if _is_ajax():
            return jsonify({"error": str(e), "steps_completed": []})
        flash(f"AI summary failed: {e}", "error")
        return redirect(url_for("lead_detail", lead_id=lead_id, tab="blocks"))

    if _is_ajax():
        return jsonify({"message": "AI summary generated.", "steps_completed": ["AI Analysis"]})
    flash("AI summary generated.", "success")
    return redirect(url_for("lead_detail", lead_id=lead_id, tab="blocks"))


@app.route("/leads/<lead_id>/auto-enrich", methods=["POST"])
def lead_auto_enrich(lead_id):
    """Full AI enrichment pipeline: LinkedIn + Website + AI Analysis."""
    lead = LeadService.get_lead(lead_id)
    if not lead:
        if _is_ajax():
            return jsonify({"error": "Lead not found.", "steps_completed": []})
        flash("Lead not found.", "error")
        return redirect(url_for("leads_list"))

    try:
        result = LeadService.auto_enrich(lead_id)
    except Exception as e:
        if _is_ajax():
            return jsonify({"error": str(e), "steps_completed": []})
        flash(f"Auto-enrichment failed: {e}", "error")
        return redirect(url_for("lead_detail", lead_id=lead_id, tab="blocks"))

    steps_done = result.get("steps_completed", [])
    msg = f"Auto-enrichment complete: {', '.join(steps_done) if steps_done else 'no new data'}."

    if _is_ajax():
        return jsonify({"message": msg, "steps_completed": steps_done, "error": result.get("error", "")})

    flash(msg, "success")
    return redirect(url_for("lead_detail", lead_id=lead_id, tab="blocks"))


@app.route("/leads/<lead_id>/ai-compose-email", methods=["POST"])
def lead_ai_compose_email(lead_id):
    """AI composes a personalized email for this lead using all context."""
    lead = LeadService.get_lead(lead_id)
    if not lead:
        return jsonify({"error": "Lead not found"}), 404

    template_id = request.form.get("template_id", "")
    custom_prompt = request.form.get("custom_prompt", "")

    template = None
    if template_id:
        template = templates_store.read_one(template_id)

    blocks = BlockService.get_blocks(lead_id)
    result = AIService.compose_email_for_lead(lead, blocks, template, custom_prompt)
    return jsonify(result)


# ── Drawer partial ──
@app.route("/partials/leads/drawer/<lead_id>")
def lead_drawer_partial(lead_id):
    lead = LeadService.get_lead(lead_id)
    blocks = BlockService.get_blocks(lead_id)[:3]
    return render_template("partials/lead_drawer.html", lead=lead, blocks=blocks)


# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
#  Campaigns
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
@app.route("/campaigns")
def campaigns_list():
    page = request.args.get("page", 1, type=int)
    filters = {}
    if g.business_id:
        filters["business_id"] = g.business_id
    result = CampaignService.get_all_campaigns(filters=filters, page=page)
    return render_template("pages/campaigns.html", **result)


@app.route("/campaigns/new", methods=["GET", "POST"])
def campaign_new():
    if request.method == "POST":
        data = {k: v for k, v in request.form.items() if v}
        if g.business_id:
            data["business_id"] = g.business_id
        campaign = CampaignService.create_campaign(data)
        flash(f"Campaign '{campaign.get('name', '')}' created.", "success")
        return redirect(url_for("campaign_detail", campaign_id=campaign["id"]))
    all_templates = templates_store.read_all()
    if g.business_id:
        all_templates = [t for t in all_templates if t.get("business_id") == g.business_id or not t.get("business_id")]
    return render_template("pages/campaign_form.html", campaign=None, all_templates=all_templates)


@app.route("/campaigns/<campaign_id>")
def campaign_detail(campaign_id):
    campaign = CampaignService.get_campaign(campaign_id)
    if not campaign:
        flash("Campaign not found.", "error")
        return redirect(url_for("campaigns_list"))

    steps = CampaignService.get_steps(campaign_id)
    enrolled = CampaignService.get_enrolled_leads(campaign_id)
    stats = CampaignService.get_campaign_stats(campaign_id)

    # Get templates for step creation
    all_templates = templates_store.read_all()

    # Get campaign drafts
    all_drafts = drafts_store.read_all()
    campaign_drafts = [d for d in all_drafts if d.get("campaign_id") == campaign_id]

    # Get all leads for enrollment
    all_leads = leads_store.read_all()
    if g.business_id:
        all_leads = [l for l in all_leads if l.get("business_id") == g.business_id]

    tab = request.args.get("tab", "overview")

    return render_template("pages/campaign_detail.html",
                           campaign=campaign, steps=steps, enrolled=enrolled,
                           stats=stats, all_templates=all_templates,
                           campaign_drafts=campaign_drafts, all_leads=all_leads, tab=tab)


@app.route("/campaigns/<campaign_id>/edit", methods=["POST"])
def campaign_edit(campaign_id):
    data = {k: v for k, v in request.form.items() if k != "id"}
    CampaignService.update_campaign(campaign_id, data)
    flash("Campaign updated.", "success")
    return redirect(url_for("campaign_detail", campaign_id=campaign_id))


@app.route("/campaigns/<campaign_id>/delete", methods=["POST"])
def campaign_delete(campaign_id):
    CampaignService.delete_campaign(campaign_id)
    flash("Campaign deleted.", "success")
    return redirect(url_for("campaigns_list"))


@app.route("/campaigns/<campaign_id>/steps/add", methods=["POST"])
def campaign_add_step(campaign_id):
    data = {k: v for k, v in request.form.items() if v}
    if g.business_id:
        data["business_id"] = g.business_id
    CampaignService.add_step(campaign_id, data)
    flash("Step added.", "success")
    return redirect(url_for("campaign_detail", campaign_id=campaign_id, tab="steps"))


@app.route("/campaigns/steps/<step_id>/edit", methods=["POST"])
def campaign_edit_step(step_id):
    data = {k: v for k, v in request.form.items() if k not in ("id", "campaign_id")}
    campaign_id = request.form.get("campaign_id", "")
    CampaignService.update_step(step_id, data)
    flash("Step updated.", "success")
    return redirect(url_for("campaign_detail", campaign_id=campaign_id, tab="steps"))


@app.route("/campaigns/steps/<step_id>/delete", methods=["POST"])
def campaign_delete_step(step_id):
    campaign_id = request.form.get("campaign_id", "")
    CampaignService.delete_step(step_id)
    flash("Step deleted.", "success")
    return redirect(url_for("campaign_detail", campaign_id=campaign_id, tab="steps"))


@app.route("/campaigns/<campaign_id>/leads/add", methods=["POST"])
def campaign_add_leads(campaign_id):
    lead_ids = request.form.getlist("lead_ids")
    if lead_ids:
        result = CampaignService.add_leads(campaign_id, lead_ids)
        flash(f"Enrolled {result['enrolled']} leads. {result['skipped']} already enrolled.", "success")
    return redirect(url_for("campaign_detail", campaign_id=campaign_id, tab="leads"))


@app.route("/campaigns/<campaign_id>/leads/remove", methods=["POST"])
def campaign_remove_leads(campaign_id):
    lead_ids = request.form.getlist("lead_ids")
    if lead_ids:
        count = CampaignService.remove_leads(campaign_id, lead_ids)
        flash(f"Removed {count} lead(s).", "success")
    return redirect(url_for("campaign_detail", campaign_id=campaign_id, tab="leads"))


@app.route("/campaigns/<campaign_id>/generate-drafts", methods=["POST"])
def campaign_generate_drafts(campaign_id):
    ai_personalize = request.form.get("ai_personalize", "false") == "true"
    result = CampaignService.generate_drafts(campaign_id, ai_personalize=ai_personalize)
    flash(f"Generated {result.get('generated', 0)} drafts.", "success")
    return redirect(url_for("campaign_detail", campaign_id=campaign_id, tab="drafts"))


@app.route("/campaigns/ai-plan", methods=["POST"])
def campaign_ai_plan():
    """AI creates a full campaign plan from a goal description."""
    goal = request.form.get("goal", "")
    if not goal:
        return jsonify({"error": "Goal description is required"}), 400

    plan = AIService.suggest_campaign_plan(goal)
    return jsonify({"plan": plan})


@app.route("/ai/suggest-template", methods=["POST"])
def ai_suggest_template():
    """AI suggests a template for a campaign step."""
    goal = request.form.get("goal", "")
    audience = request.form.get("audience", "")
    if not goal:
        return jsonify({"error": "Goal description is required"}), 400

    suggestion = AIService.suggest_template(goal, audience)
    return jsonify({"suggestion": suggestion})


# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
#  Drafts
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
@app.route("/drafts")
def drafts_list():
    page = request.args.get("page", 1, type=int)
    status = request.args.get("status", "")
    campaign_id = request.args.get("campaign_id", "")
    search = request.args.get("q", "")

    filters = {}
    if g.business_id:
        filters["business_id"] = g.business_id
    if status:
        filters["status"] = status
    if campaign_id:
        filters["campaign_id"] = campaign_id

    result = drafts_store.read_filtered(
        filters=filters,
        search=search,
        search_fields=["to_email", "to_name", "subject"],
        page=page,
    )

    # Get campaigns for filter dropdown
    all_campaigns = campaigns_store.read_all()

    return render_template("pages/drafts.html", **result,
                           all_campaigns=all_campaigns,
                           current_status=status, current_campaign=campaign_id, search=search)


@app.route("/drafts/<draft_id>")
def draft_detail(draft_id):
    draft = drafts_store.read_one(draft_id)
    if not draft:
        flash("Draft not found.", "error")
        return redirect(url_for("drafts_list"))
    return render_template("partials/draft_preview.html", draft=draft)


@app.route("/drafts/<draft_id>/approve", methods=["POST"])
def draft_approve(draft_id):
    drafts_store.update(draft_id, {"status": "approved"})
    draft = drafts_store.read_one(draft_id)
    if draft and draft.get("campaign_id"):
        campaign = campaigns_store.read_one(draft["campaign_id"])
        if campaign:
            campaigns_store.update(draft["campaign_id"], {
                "approved_count": str(int(campaign.get("approved_count", "0")) + 1)
            })
    EventService.log("draft", draft_id, "draft.approved", {"draft_id": draft_id})
    flash("Draft approved.", "success")
    return redirect(request.referrer or url_for("drafts_list"))


@app.route("/drafts/<draft_id>/reject", methods=["POST"])
def draft_reject(draft_id):
    note = request.form.get("review_note", "")
    drafts_store.update(draft_id, {"status": "rejected", "review_note": note})
    EventService.log("draft", draft_id, "draft.rejected", {"draft_id": draft_id, "note": note})
    flash("Draft rejected.", "success")
    return redirect(request.referrer or url_for("drafts_list"))


@app.route("/drafts/<draft_id>/edit", methods=["POST"])
def draft_edit(draft_id):
    data = {k: v for k, v in request.form.items() if k != "id"}
    drafts_store.update(draft_id, data)
    flash("Draft updated.", "success")
    return redirect(request.referrer or url_for("drafts_list"))


@app.route("/drafts/<draft_id>/ai-review", methods=["POST"])
def draft_ai_review(draft_id):
    """AI reviews a draft for quality, tone, and spam triggers."""
    draft = drafts_store.read_one(draft_id)
    if not draft:
        return jsonify({"error": "Draft not found"}), 404

    review = AIService.review_draft(draft)
    # Save review to draft
    drafts_store.update(draft_id, {
        "ai_review_score": str(review.get("score", 0)),
        "ai_review_notes": review.get("notes", ""),
    })
    return jsonify(review)


@app.route("/drafts/bulk-approve", methods=["POST"])
def drafts_bulk_approve():
    ids = request.form.getlist("draft_ids")
    for did in ids:
        drafts_store.update(did, {"status": "approved"})
        EventService.log("draft", did, "draft.approved", {"draft_id": did})
    flash(f"Approved {len(ids)} draft(s).", "success")
    return redirect(url_for("drafts_list"))


# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
#  Outbox / Sent
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
@app.route("/outbox")
def outbox():
    tab = request.args.get("tab", "queue")
    page = request.args.get("page", 1, type=int)

    if tab == "queue":
        result = EmailService.get_queue(page=page)
    else:
        result = EmailService.get_sent_emails(page=page)

    return render_template("pages/outbox.html", **result, tab=tab)


@app.route("/outbox/send/<draft_id>", methods=["POST"])
def outbox_send(draft_id):
    result = EmailService.send_draft(draft_id)
    if result.get("success"):
        flash("Email sent successfully.", "success")
    else:
        flash(f"Send failed: {result.get('error', 'Unknown')}", "error")
    return redirect(url_for("outbox"))


@app.route("/outbox/send-all", methods=["POST"])
def outbox_send_all():
    queue = EmailService.get_queue(per_page=1000)
    draft_ids = [d["id"] for d in queue.get("rows", [])]
    settings = _load_settings()
    delay = settings.get("send_throttle_seconds", 2)
    results = EmailService.send_batch(draft_ids, delay_seconds=delay)
    sent = sum(1 for r in results if r.get("success"))
    failed = len(results) - sent
    flash(f"Sent {sent} email(s). {failed} failed.", "success" if failed == 0 else "warning")
    return redirect(url_for("outbox", tab="sent"))


@app.route("/outbox/retry/<sent_id>", methods=["POST"])
def outbox_retry(sent_id):
    result = EmailService.retry_send(sent_id)
    if result.get("success"):
        flash("Retry successful.", "success")
    else:
        flash(f"Retry failed: {result.get('error', 'Unknown')}", "error")
    return redirect(url_for("outbox", tab="sent"))


@app.route("/outbox/detail/<sent_id>")
def outbox_detail(sent_id):
    sent = EmailService.get_sent_email(sent_id)
    if not sent:
        flash("Record not found.", "error")
        return redirect(url_for("outbox", tab="sent"))
    return render_template("partials/sent_detail.html", sent=sent)


@app.route("/outbox/export")
def outbox_export():
    rows = sent_emails_store.read_all()
    if not rows:
        flash("No sent emails to export.", "info")
        return redirect(url_for("outbox", tab="sent"))

    from services.schemas import SENT_EMAILS_HEADERS
    buf = io.StringIO()
    writer = csv.DictWriter(buf, fieldnames=SENT_EMAILS_HEADERS, extrasaction="ignore")
    writer.writeheader()
    writer.writerows(rows)
    return Response(
        buf.getvalue(),
        mimetype="text/csv",
        headers={"Content-Disposition": "attachment; filename=sent_emails_export.csv"},
    )


# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
#  Templates
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
@app.route("/templates")
def templates_list():
    page = request.args.get("page", 1, type=int)
    filters = {}
    if g.business_id:
        filters["business_id"] = g.business_id
    result = TemplateService.get_all_templates(filters=filters, page=page)

    # Library templates & MJML blocks for the tabs
    library_templates = TemplateService.get_library_templates()
    all_blocks = TemplateService.get_block_library()

    return render_template("pages/templates.html", **result,
                           library_templates=library_templates,
                           template_blocks=all_blocks)


@app.route("/templates/new", methods=["GET", "POST"])
def template_new():
    if request.method == "POST":
        data = {k: v for k, v in request.form.items() if v}
        if g.business_id:
            data["business_id"] = g.business_id
        template = TemplateService.create_template(data)
        flash(f"Template '{template.get('name', '')}' created.", "success")
        return redirect(url_for("templates_list"))

    # Get template blocks for the block library
    all_blocks = template_blocks_store.read_all()
    return render_template("pages/template_form.html", template=None,
                           variables=TemplateService.AVAILABLE_VARIABLES,
                           template_blocks=all_blocks)


@app.route("/templates/<template_id>/edit", methods=["GET", "POST"])
def template_edit(template_id):
    template = TemplateService.get_template(template_id)
    if not template:
        flash("Template not found.", "error")
        return redirect(url_for("templates_list"))

    if request.method == "POST":
        data = {k: v for k, v in request.form.items() if k != "id"}
        TemplateService.update_template(template_id, data)
        flash("Template updated.", "success")
        return redirect(url_for("templates_list"))

    all_blocks = template_blocks_store.read_all()
    return render_template("pages/template_form.html", template=template,
                           variables=TemplateService.AVAILABLE_VARIABLES,
                           template_blocks=all_blocks)


@app.route("/templates/<template_id>/delete", methods=["POST"])
def template_delete(template_id):
    TemplateService.delete_template(template_id)
    flash("Template deleted.", "success")
    return redirect(url_for("templates_list"))


@app.route("/templates/<template_id>/preview")
def template_preview(template_id):
    rendered = TemplateService.preview_template(template_id)
    return render_template("partials/template_preview.html", rendered=rendered)


@app.route("/templates/compile-mjml", methods=["POST"])
def template_compile_mjml():
    """Compile MJML to HTML (live preview endpoint)."""
    mjml_source = request.form.get("mjml", "") or request.json.get("mjml", "")
    if not mjml_source:
        return jsonify({"error": "No MJML provided"}), 400

    html_output = TemplateService.compile_mjml(mjml_source)
    return jsonify({"html": html_output})


@app.route("/templates/ai-generate", methods=["POST"])
def template_ai_generate():
    """AI generates a full email template from a description."""
    description = request.form.get("description", "") or request.json.get("description", "")
    template_type = request.form.get("template_type", "html") or request.json.get("template_type", "html")
    if not description:
        return jsonify({"error": "Description is required"}), 400

    result = AIService.generate_email_template(description, template_type)
    return jsonify(result)


@app.route("/templates/ai-create", methods=["POST"])
def template_ai_create():
    """AI creates a template with tone/style/category options (from templates list page)."""
    data = request.json or {}
    description = data.get("description", "")
    template_type = data.get("template_type", "mjml")
    tone = data.get("tone", "professional")
    style = data.get("style", "modern")
    category = data.get("category", "cold_outreach")

    if not description:
        return jsonify({"error": "Description is required"}), 400

    result = AIService.generate_email_template(
        description, template_type, tone=tone, style=style, category=category
    )
    return jsonify(result)


@app.route("/templates/ai-save", methods=["POST"])
def template_ai_save():
    """Save an AI-generated template."""
    data = {k: v for k, v in request.form.items() if v}
    if g.business_id:
        data["business_id"] = g.business_id
    template = TemplateService.create_template(data)
    flash(f"AI template '{template.get('name', '')}' saved.", "success")
    return redirect(url_for("templates_list"))


@app.route("/templates/library/clone/<template_id>", methods=["POST"])
def template_library_clone(template_id):
    """Clone a library template into user's templates."""
    template = TemplateService.clone_library_template(template_id, g.business_id or "")
    if template:
        flash(f"Template '{template.get('name', '')}' cloned from library.", "success")
    else:
        flash("Library template not found.", "error")
    return redirect(url_for("templates_list"))


@app.route("/templates/ai-section", methods=["POST"])
def template_ai_section():
    """AI generates content for a specific email section."""
    section_prompt = request.form.get("prompt", "") or request.json.get("prompt", "")
    context = request.form.get("context", "") or request.json.get("context", "")
    if not section_prompt:
        return jsonify({"error": "Prompt is required"}), 400

    content = AIService.generate_section_content(section_prompt, context)
    return jsonify({"content": content})


# ── Template Blocks Library ──
@app.route("/templates/blocks")
def template_blocks_list():
    """Get all reusable template blocks."""
    blocks = template_blocks_store.read_all()
    return jsonify({"blocks": blocks})


@app.route("/templates/blocks/add", methods=["POST"])
def template_block_add():
    data = {k: v for k, v in request.form.items() if v}
    if g.business_id:
        data["business_id"] = g.business_id
    block = template_blocks_store.append(data)
    flash("Template block saved.", "success")
    return redirect(request.referrer or url_for("templates_list"))


@app.route("/templates/blocks/delete/<block_id>", methods=["POST"])
def template_block_delete(block_id):
    """Delete a template block."""
    template_blocks_store.delete(block_id)
    flash("Block deleted.", "success")
    return redirect(request.referrer or url_for("templates_list"))


# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
#  Asset Library (Images, Logos, SVGs)
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
@app.route("/assets")
def assets_library():
    """Asset library page — browse, upload, copy embed links."""
    filters = {}
    if g.business_id:
        filters["business_id"] = g.business_id
    category = request.args.get("category", "")
    if category:
        filters["category"] = category
    all_assets = media_assets_store.read_all()
    # Apply filters
    assets = [a for a in all_assets if all(a.get(k) == v for k, v in filters.items())]
    assets.sort(key=lambda x: x.get("created_at", ""), reverse=True)
    categories = sorted(set(a.get("category", "general") for a in all_assets if a.get("category")))
    return render_template("pages/assets.html", assets=assets, categories=categories,
                           current_category=category, total=len(assets))


@app.route("/assets/upload", methods=["POST"])
def assets_upload():
    """Upload one or more image/SVG files to the asset library."""
    import uuid
    from datetime import datetime

    files = request.files.getlist("files")
    category = request.form.get("category", "general")
    alt_text = request.form.get("alt_text", "")

    if not files or all(f.filename == "" for f in files):
        flash("No files selected.", "error")
        return redirect(url_for("assets_library"))

    uploaded = 0
    for f in files:
        if not f or f.filename == "":
            continue
        ext = f.filename.rsplit(".", 1)[-1].lower() if "." in f.filename else ""
        if ext not in ALLOWED_EXTENSIONS:
            flash(f"'{f.filename}' — unsupported type (.{ext}). Allowed: {', '.join(ALLOWED_EXTENSIONS)}", "error")
            continue

        # Read file to check size
        data = f.read()
        if len(data) > MAX_FILE_SIZE:
            flash(f"'{f.filename}' exceeds 5 MB limit.", "error")
            continue

        # Generate unique filename
        asset_id = str(uuid.uuid4())[:12]
        safe_name = f"{asset_id}.{ext}"
        filepath = os.path.join(UPLOADS_DIR, safe_name)

        with open(filepath, "wb") as out:
            out.write(data)

        # Detect dimensions for raster images
        width, height = "", ""
        mime_type = f"image/{ext}" if ext != "svg" else "image/svg+xml"
        if ext == "ico":
            mime_type = "image/x-icon"

        media_assets_store.append({
            "id": asset_id,
            "business_id": g.business_id or "",
            "filename": safe_name,
            "original_name": f.filename,
            "mime_type": mime_type,
            "file_size": str(len(data)),
            "width": width,
            "height": height,
            "alt_text": alt_text or f.filename.rsplit(".", 1)[0],
            "category": category,
            "url": f"/static/uploads/{safe_name}",
            "created_at": datetime.utcnow().isoformat(),
        })
        uploaded += 1

    if uploaded:
        flash(f"{uploaded} asset(s) uploaded successfully.", "success")
    return redirect(url_for("assets_library"))


@app.route("/assets/delete/<asset_id>", methods=["POST"])
def assets_delete(asset_id):
    """Delete an asset from the library and disk."""
    asset = media_assets_store.read_one(asset_id)
    if asset:
        filepath = os.path.join(UPLOADS_DIR, asset.get("filename", ""))
        if os.path.exists(filepath):
            os.remove(filepath)
        media_assets_store.delete(asset_id)
        flash("Asset deleted.", "success")
    else:
        flash("Asset not found.", "error")
    return redirect(url_for("assets_library"))


@app.route("/assets/update/<asset_id>", methods=["POST"])
def assets_update(asset_id):
    """Update asset metadata (alt text, category)."""
    data = request.form.to_dict()
    updates = {}
    if "alt_text" in data:
        updates["alt_text"] = data["alt_text"]
    if "category" in data:
        updates["category"] = data["category"]
    if updates:
        media_assets_store.update(asset_id, updates)
        flash("Asset updated.", "success")
    return redirect(url_for("assets_library"))


@app.route("/api/assets")
def api_assets_list():
    """JSON API for assets — used by template editor to browse & embed."""
    filters = {}
    if g.business_id:
        filters["business_id"] = g.business_id
    category = request.args.get("category", "")
    if category:
        filters["category"] = category
    all_assets = media_assets_store.read_all()
    assets = [a for a in all_assets if all(a.get(k) == v for k, v in filters.items())]
    assets.sort(key=lambda x: x.get("created_at", ""), reverse=True)
    return jsonify(assets)


# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
#  Tools
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
@app.route("/tools/chat", methods=["GET"])
def tools_chat():
    # Pre-load context if lead_id or campaign_id is provided
    context = {}
    lead_id = request.args.get("lead_id", "")
    campaign_id = request.args.get("campaign_id", "")
    if lead_id:
        lead = LeadService.get_lead(lead_id)
        if lead:
            context["lead"] = lead
            context["blocks"] = BlockService.get_blocks(lead_id)
    if campaign_id:
        campaign = CampaignService.get_campaign(campaign_id)
        if campaign:
            context["campaign"] = campaign

    # Get all leads for "save to lead" dropdown
    all_leads = leads_store.read_all()
    if g.business_id:
        all_leads = [l for l in all_leads if l.get("business_id") == g.business_id]

    return render_template("pages/tools_chat.html", context=context, all_leads=all_leads)


@app.route("/tools/chat/send", methods=["POST"])
def tools_chat_send():
    prompt = request.form.get("prompt", "")
    system_prompt = request.form.get("system_prompt", "")
    lead_id = request.form.get("lead_id", "")
    campaign_id = request.form.get("campaign_id", "")
    include_stats = request.form.get("include_stats", "false") == "true"

    if not prompt:
        return jsonify({"error": "Prompt is required"}), 400

    # Build context data for context-aware chat
    context_data = {}
    if lead_id:
        lead = LeadService.get_lead(lead_id)
        if lead:
            context_data["lead"] = lead
            blocks = BlockService.get_blocks(lead_id)
            if blocks:
                context_data["lead_blocks"] = [
                    {"type": b.get("block_type"), "title": b.get("title"), "content": b.get("content", "")[:500]}
                    for b in blocks[:10]
                ]
    if campaign_id:
        campaign = CampaignService.get_campaign(campaign_id)
        if campaign:
            context_data["campaign"] = campaign
    if include_stats:
        biz = g.business_id or ""
        all_leads = leads_store.read_all()
        all_campaigns = campaigns_store.read_all()
        all_drafts = drafts_store.read_all()
        if biz:
            all_leads = [l for l in all_leads if l.get("business_id") == biz]
            all_campaigns = [c for c in all_campaigns if c.get("business_id") == biz]
            all_drafts = [d for d in all_drafts if d.get("business_id") == biz]
        context_data["pipeline_stats"] = {
            "total_leads": len(all_leads),
            "total_campaigns": len(all_campaigns),
            "total_drafts": len(all_drafts),
            "leads_with_email": sum(1 for l in all_leads if l.get("email")),
        }

    # Use context-aware chat if context is available
    if context_data:
        response = AIService.context_aware_chat(prompt, system_prompt=system_prompt or None, context=context_data)
    else:
        response = AIService.chat(prompt, system_prompt=system_prompt or None)

    return jsonify({"response": response})


@app.route("/tools/chat/save-to-lead", methods=["POST"])
def tools_chat_save_to_lead():
    lead_id = request.form.get("lead_id", "")
    content = request.form.get("content", "")
    title = request.form.get("title", "AI Chat Response")
    if lead_id and content:
        BlockService.add_block(lead_id, "ai_summary", title, content, "kiro_chat")
        flash("Saved to lead.", "success")
    return redirect(url_for("tools_chat"))


@app.route("/tools/jina", methods=["GET"])
def tools_jina():
    return render_template("pages/tools_jina.html")


@app.route("/tools/jina/fetch", methods=["POST"])
def tools_jina_fetch():
    url = request.form.get("url", "")
    if not url:
        return jsonify({"error": "URL is required"}), 400

    markdown = JinaService.fetch_url(url)
    return jsonify({"markdown": markdown})


@app.route("/tools/jina/save-to-lead", methods=["POST"])
def tools_jina_save_to_lead():
    lead_id = request.form.get("lead_id", "")
    content = request.form.get("content", "")
    url = request.form.get("url", "")
    if lead_id and content:
        BlockService.add_block(lead_id, "website_markdown", f"Website: {url}", content, "jina_reader")
        flash("Saved to lead.", "success")
    return redirect(url_for("tools_jina"))


@app.route("/tools/linkedin", methods=["GET"])
def tools_linkedin():
    return render_template("pages/tools_linkedin.html")


@app.route("/tools/linkedin/scrape", methods=["POST"])
def tools_linkedin_scrape():
    url = request.form.get("url", "")
    if not url:
        return jsonify({"error": "LinkedIn URL is required"}), 400

    profile = LinkedInService.scrape_profile(url)
    return jsonify(profile)


@app.route("/tools/linkedin/save-to-lead", methods=["POST"])
def tools_linkedin_save_to_lead():
    lead_id = request.form.get("lead_id", "")
    content = request.form.get("content", "")
    if lead_id and content:
        BlockService.add_block(lead_id, "linkedin_data", "LinkedIn Profile", content, "linkedin_scraper")
        flash("Saved to lead.", "success")
    return redirect(url_for("tools_linkedin"))


@app.route("/tools/linkedin/create-lead", methods=["POST"])
def tools_linkedin_create_lead():
    """Create a new lead from scraped LinkedIn data."""
    data = request.form.to_dict()
    lead_data = {
        "full_name": data.get("name", ""),
        "first_name": data.get("name", "").split(" ")[0] if data.get("name") else "",
        "last_name": " ".join(data.get("name", "").split(" ")[1:]) if data.get("name") else "",
        "position": data.get("headline", ""),
        "linkedin_url": data.get("linkedin_url", ""),
        "city": data.get("location", ""),
    }
    if g.business_id:
        lead_data["business_id"] = g.business_id
    lead = LeadService.add_lead_manually(lead_data)
    flash(f"Lead '{lead.get('full_name', '')}' created from LinkedIn.", "success")
    return redirect(url_for("lead_detail", lead_id=lead["id"]))


# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
#  Settings
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
@app.route("/settings", methods=["GET", "POST"])
def settings_page():
    if request.method == "POST":
        settings = _load_settings()
        # Toggle booleans
        settings["mock_email"] = "mock_email" in request.form
        settings["ai_features"] = "ai_features" in request.form
        settings["ai_email_writing"] = "ai_email_writing" in request.form
        settings["ai_draft_review"] = "ai_draft_review" in request.form
        settings["ai_lead_scoring"] = "ai_lead_scoring" in request.form
        settings["ai_send_time_optimizer"] = "ai_send_time_optimizer" in request.form
        settings["auto_linkedin_scrape"] = "auto_linkedin_scrape" in request.form
        settings["auto_website_fetch"] = "auto_website_fetch" in request.form
        settings["auto_enrich_on_view"] = "auto_enrich_on_view" in request.form
        # Numeric
        settings["send_throttle_seconds"] = int(request.form.get("send_throttle_seconds", 2))
        settings["ai_temperature"] = float(request.form.get("ai_temperature", 0.7))
        settings["ai_max_tokens"] = int(request.form.get("ai_max_tokens", 2000))
        # Strings
        settings["default_sender_name"] = request.form.get("default_sender_name", "TechRealm")
        settings["default_sender_email"] = request.form.get("default_sender_email", "noreply@techrealm.online")
        settings["ai_system_prompt"] = request.form.get("ai_system_prompt", "")
        settings["ai_email_system_prompt"] = request.form.get("ai_email_system_prompt", "")
        _save_settings(settings)
        flash("Settings saved.", "success")
        return redirect(url_for("settings_page"))

    settings = _load_settings()

    # Get AI prompts for this business
    ai_prompts = []
    if g.business_id:
        all_prompts = ai_prompts_store.read_all()
        ai_prompts = [p for p in all_prompts if p.get("business_id") == g.business_id]

    return render_template("pages/settings.html", settings=settings, ai_prompts=ai_prompts)


@app.route("/settings/ai-prompts/save", methods=["POST"])
def settings_save_ai_prompt():
    """Save a custom AI prompt configuration."""
    data = {k: v for k, v in request.form.items() if v}
    if g.business_id:
        data["business_id"] = g.business_id

    prompt_id = data.pop("prompt_id", "")
    if prompt_id:
        ai_prompts_store.update(prompt_id, data)
    else:
        ai_prompts_store.append(data)

    flash("AI prompt saved.", "success")
    return redirect(url_for("settings_page"))


@app.route("/settings/ai-prompts/delete/<prompt_id>", methods=["POST"])
def settings_delete_ai_prompt(prompt_id):
    """Delete a custom AI prompt."""
    ai_prompts_store.delete(prompt_id)
    flash("AI prompt deleted.", "success")
    return redirect(url_for("settings_page"))


@app.route("/settings/clear-data", methods=["POST"])
def settings_clear_data():
    """Clear all data files."""
    import glob
    for f in glob.glob(os.path.join(DATA_DIR, "*.csv")):
        os.remove(f)
    # Re-initialize stores
    from services.schemas import (
        leads_store, leads_custom_store, blocks_store, campaigns_store,
        campaign_steps_store, campaign_leads_store, templates_store,
        drafts_store, sent_emails_store, events_store, errors_store,
        businesses_store, business_assets_store, template_blocks_store,
        ai_prompts_store, media_assets_store,
    )
    for store in [leads_store, leads_custom_store, blocks_store, campaigns_store,
                  campaign_steps_store, campaign_leads_store, templates_store,
                  drafts_store, sent_emails_store, events_store, errors_store,
                  businesses_store, business_assets_store, template_blocks_store,
                  ai_prompts_store, media_assets_store]:
        store._ensure_file()

    flash("All data cleared.", "success")
    return redirect(url_for("settings_page"))


# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
#  Search (HTMX partial)
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
@app.route("/partials/search")
def search_partial():
    q = request.args.get("q", "").strip()
    if not q or len(q) < 2:
        return ""

    results = []

    # Search businesses
    biz_results = businesses_store.read_filtered(
        search=q,
        search_fields=["name", "domain", "industry"],
        per_page=3,
    )
    for b in biz_results["rows"]:
        results.append({
            "type": "Business",
            "title": b.get("name", ""),
            "subtitle": b.get("domain", ""),
            "url": url_for("business_detail", business_id=b["id"]),
            "icon": "solar:buildings-linear",
        })

    # Search leads
    lead_results = leads_store.read_filtered(
        search=q,
        search_fields=["full_name", "email", "org_name"],
        per_page=5,
    )
    for lead in lead_results["rows"]:
        results.append({
            "type": "Lead",
            "title": lead.get("full_name", "Unknown"),
            "subtitle": lead.get("email", ""),
            "url": url_for("lead_detail", lead_id=lead["id"]),
            "icon": "solar:user-linear",
        })

    # Search campaigns
    campaign_results = campaigns_store.read_filtered(
        search=q,
        search_fields=["name", "description"],
        per_page=3,
    )
    for c in campaign_results["rows"]:
        results.append({
            "type": "Campaign",
            "title": c.get("name", ""),
            "subtitle": c.get("status", ""),
            "url": url_for("campaign_detail", campaign_id=c["id"]),
            "icon": "solar:letter-linear",
        })

    # Search templates
    tmpl_results = templates_store.read_filtered(
        search=q,
        search_fields=["name", "subject"],
        per_page=3,
    )
    for t in tmpl_results["rows"]:
        results.append({
            "type": "Template",
            "title": t.get("name", ""),
            "subtitle": t.get("subject", ""),
            "url": url_for("template_edit", template_id=t["id"]),
            "icon": "solar:copy-linear",
        })

    return render_template("partials/search_results.html", results=results, query=q)


# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
#  JSON API endpoints (for AJAX context loading)
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
@app.route("/api/lead/<lead_id>", methods=["GET"])
def api_get_lead(lead_id):
    """Return lead data as JSON for context loading."""
    lead = LeadService.get_lead(lead_id)
    if not lead:
        return jsonify({"error": "Lead not found"}), 404
    return jsonify({"lead": lead})


@app.route("/api/campaign/<campaign_id>", methods=["GET"])
def api_get_campaign(campaign_id):
    """Return campaign data as JSON for context loading."""
    campaign = CampaignService.get_campaign(campaign_id)
    if not campaign:
        return jsonify({"error": "Campaign not found"}), 404
    return jsonify({"campaign": campaign})


@app.route("/api/analytics/summary", methods=["GET"])
def api_analytics_summary():
    """Return the aggregate analytics payload for the current business as JSON."""
    summary = AnalyticsService.build_summary(getattr(g, "business_id", ""))
    return jsonify(summary)


# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
#  Error handlers
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
@app.errorhandler(404)
def not_found(e):
    return render_template("pages/404.html"), 404


@app.errorhandler(500)
def server_error(e):
    EventService.log_error("app", "500", str(e))
    return render_template("pages/500.html"), 500


# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
#  Entry point
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
if __name__ == "__main__":
    port = int(os.getenv("PORT", "5005"))
    debug = os.getenv("FLASK_DEBUG", "1") == "1"
    print("=" * 60)
    print("  AI Based Email Marketing — Control Center")
    print(f"  Running on http://localhost:{port}")
    print("=" * 60)
    app.run(host="0.0.0.0", port=port, debug=debug)
