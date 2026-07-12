"""
CSV Schema Definitions — All CSV headers and store instances.
"""

import os

from services.csv_store import CSVStore

DATA_DIR = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "data")

# ── CSV Headers ──

# ── Business / Multi-Tenant ──
BUSINESSES_HEADERS = [
    "id", "name", "domain", "website_url", "industry", "description",
    "what_they_sell", "logo_url", "contact_email", "contact_phone",
    "address", "city", "state", "country",
    "sender_name", "sender_email", "brevo_api_key",
    "ai_system_prompt", "ai_temperature",
    "status", "created_at", "updated_at",
]

BUSINESS_ASSETS_HEADERS = [
    "id", "business_id", "asset_type", "name", "content", "metadata_json",
    "created_at", "updated_at",
]

# ── Leads ──
LEADS_MASTER_HEADERS = [
    "id", "business_id", "person_id", "first_name", "last_name", "full_name",
    "email", "email_status", "linkedin_url", "position", "seniority",
    "functional", "city", "state", "country",
    "org_name", "org_website", "org_linkedin_url", "org_founded_year",
    "org_industry", "org_size", "org_city", "org_state", "org_country",
    "org_description", "org_specialities",
    "tags", "score", "source", "status",
    "enrichment_status", "last_enriched_at",
    "created_at", "updated_at",
]

LEADS_CUSTOM_HEADERS = [
    "id", "business_id", "lead_id", "field_name", "field_value", "field_type",
    "created_at", "updated_at",
]

LEAD_BLOCKS_HEADERS = [
    "id", "business_id", "lead_id", "block_type", "title", "content", "source_tool",
    "sort_order", "pinned", "created_at", "updated_at",
]

# ── Campaigns ──
CAMPAIGNS_HEADERS = [
    "id", "business_id", "name", "description", "sender_name", "sender_email",
    "status", "leads_count", "drafted_count", "approved_count",
    "sent_count", "failed_count",
    "ai_personalize", "ai_goal",
    "created_at", "updated_at",
]

CAMPAIGN_STEPS_HEADERS = [
    "id", "business_id", "campaign_id", "step_number", "template_id",
    "delay_days", "delay_hours", "subject_override",
    "ai_variant_subject", "ai_variant_body",
    "status", "created_at",
]

CAMPAIGN_LEADS_HEADERS = [
    "id", "business_id", "campaign_id", "lead_id", "current_step", "status",
    "enrolled_at", "updated_at",
]

# ── Templates ──
TEMPLATES_HEADERS = [
    "id", "business_id", "name", "subject", "html_body", "text_body",
    "mjml_body", "template_type",
    "variables_used", "category",
    "ai_section_prompts_json",
    "created_at", "updated_at",
]

# ── Template Blocks (reusable MJML snippets) ──
TEMPLATE_BLOCKS_HEADERS = [
    "id", "business_id", "name", "block_type", "mjml_content", "html_content",
    "description", "thumbnail_url", "sort_order",
    "created_at", "updated_at",
]

# ── Drafts ──
DRAFTS_HEADERS = [
    "id", "business_id", "lead_id", "campaign_id", "campaign_step_id", "template_id",
    "sender_name", "sender_email", "to_email", "to_name",
    "subject", "html_body", "text_body",
    "status", "reviewed_by", "review_note",
    "ai_review_score", "ai_review_notes", "ai_personalized",
    "created_at", "updated_at",
]

# ── Sent Emails ──
SENT_EMAILS_HEADERS = [
    "id", "business_id", "draft_id", "lead_id", "campaign_id",
    "sender_email", "to_email", "to_name", "subject", "html_body",
    "status", "brevo_message_id",
    "brevo_request_payload", "brevo_response_payload", "brevo_http_status",
    "error_message", "attempt_number", "sent_at", "created_at",
]

# ── Logs ──
EVENTS_LOG_HEADERS = [
    "id", "business_id", "entity_type", "entity_id", "event_type", "event_data", "created_at",
]

ERRORS_LOG_HEADERS = [
    "id", "business_id", "source", "error_type", "error_message", "stack_trace",
    "context_data", "created_at",
]

SAVED_VIEWS_HEADERS = [
    "id", "business_id", "name", "entity_type", "filter_json", "column_config_json",
    "sort_json", "is_default", "created_at",
]

# ── A/B Testing (experiment exposures + conversions) ──
AB_EVENTS_HEADERS = [
    "id", "business_id", "experiment_key", "variant", "event_type",
    "visitor_id", "metadata", "created_at", "updated_at",
]

# ── Caches ──
LINKEDIN_CACHE_HEADERS = [
    "id", "business_id", "lead_id", "linkedin_url", "profile_json", "scraped_at",
]

WEBSITE_CACHE_HEADERS = [
    "id", "business_id", "lead_id", "domain", "markdown_content", "fetched_at",
]

# ── Media Library (uploaded images, logos, SVGs) ──
MEDIA_ASSETS_HEADERS = [
    "id", "business_id", "filename", "original_name", "mime_type",
    "file_size", "width", "height", "alt_text", "category",
    "url", "created_at",
]

# ── AI Config per business ──
AI_PROMPTS_HEADERS = [
    "id", "business_id", "prompt_key", "system_prompt", "user_prompt_template",
    "temperature", "max_tokens", "is_active", "created_at", "updated_at",
]


# ── Store Instances (singletons) ──

def _store(name: str, headers: list[str]) -> CSVStore:
    return CSVStore(os.path.join(DATA_DIR, name), headers)


businesses_store = _store("businesses.csv", BUSINESSES_HEADERS)
business_assets_store = _store("business_assets.csv", BUSINESS_ASSETS_HEADERS)
leads_store = _store("leads_master.csv", LEADS_MASTER_HEADERS)
leads_custom_store = _store("leads_custom.csv", LEADS_CUSTOM_HEADERS)
blocks_store = _store("lead_blocks.csv", LEAD_BLOCKS_HEADERS)
campaigns_store = _store("campaigns.csv", CAMPAIGNS_HEADERS)
campaign_steps_store = _store("campaign_steps.csv", CAMPAIGN_STEPS_HEADERS)
campaign_leads_store = _store("campaign_leads.csv", CAMPAIGN_LEADS_HEADERS)
templates_store = _store("templates.csv", TEMPLATES_HEADERS)
template_blocks_store = _store("template_blocks.csv", TEMPLATE_BLOCKS_HEADERS)
drafts_store = _store("drafts.csv", DRAFTS_HEADERS)
sent_emails_store = _store("sent_emails.csv", SENT_EMAILS_HEADERS)
events_store = _store("events_log.csv", EVENTS_LOG_HEADERS)
errors_store = _store("errors_log.csv", ERRORS_LOG_HEADERS)
saved_views_store = _store("saved_views.csv", SAVED_VIEWS_HEADERS)
ab_events_store = _store("ab_events.csv", AB_EVENTS_HEADERS)
linkedin_cache_store = _store("linkedin_cache.csv", LINKEDIN_CACHE_HEADERS)
website_cache_store = _store("website_cache.csv", WEBSITE_CACHE_HEADERS)
ai_prompts_store = _store("ai_prompts.csv", AI_PROMPTS_HEADERS)
media_assets_store = _store("media_assets.csv", MEDIA_ASSETS_HEADERS)
