"""
Template Service — Email template CRUD + MJML compilation + block library.
"""

import json
import re
import subprocess
import shutil
import tempfile
import os

from services.schemas import templates_store, template_blocks_store, LEADS_MASTER_HEADERS
from services.event_service import EventService


class TemplateService:
    """Email template management with MJML support."""

    # Available merge variables (from lead fields)
    AVAILABLE_VARIABLES = [h for h in LEADS_MASTER_HEADERS
                           if h not in ("id", "business_id", "created_at", "updated_at")]

    # Default MJML blocks for the block library
    DEFAULT_BLOCKS = {
        "header": {
            "name": "Header with Logo",
            "block_type": "header",
            "mjml_content": """<mj-section background-color="#ffffff" padding="20px 0">
  <mj-column>
    <mj-image src="{{logo_url}}" alt="{{org_name}}" width="150px" align="left" />
  </mj-column>
</mj-section>""",
            "description": "Company header with logo",
        },
        "cta": {
            "name": "Call to Action Button",
            "block_type": "cta",
            "mjml_content": """<mj-section background-color="#ffffff" padding="20px 0">
  <mj-column>
    <mj-button background-color="#6366f1" color="#ffffff" font-size="14px" border-radius="8px" padding="12px 24px" href="{{cta_url}}">
      {{cta_text}}
    </mj-button>
  </mj-column>
</mj-section>""",
            "description": "Prominent call-to-action button",
        },
        "testimonial": {
            "name": "Testimonial Quote",
            "block_type": "testimonial",
            "mjml_content": """<mj-section background-color="#f9fafb" padding="20px" border-radius="8px">
  <mj-column>
    <mj-text font-style="italic" color="#4b5563" font-size="14px" line-height="1.6">
      "{{testimonial_text}}"
    </mj-text>
    <mj-text color="#9ca3af" font-size="12px">— {{testimonial_author}}, {{testimonial_company}}</mj-text>
  </mj-column>
</mj-section>""",
            "description": "Customer testimonial block",
        },
        "signature": {
            "name": "Email Signature",
            "block_type": "signature",
            "mjml_content": """<mj-section padding="20px 0">
  <mj-column>
    <mj-divider border-color="#e5e7eb" border-width="1px" padding="0 0 15px 0" />
    <mj-text font-size="13px" color="#374151" line-height="1.5">
      <strong>{{sender_name}}</strong><br/>
      {{sender_title}}<br/>
      {{org_name}}<br/>
      <a href="mailto:{{sender_email}}" style="color: #6366f1;">{{sender_email}}</a>
    </mj-text>
  </mj-column>
</mj-section>""",
            "description": "Professional email signature",
        },
        "two_column": {
            "name": "Two Column Layout",
            "block_type": "layout",
            "mjml_content": """<mj-section padding="20px 0">
  <mj-column>
    <mj-text font-size="14px" color="#374151" line-height="1.6">
      {{left_content}}
    </mj-text>
  </mj-column>
  <mj-column>
    <mj-text font-size="14px" color="#374151" line-height="1.6">
      {{right_content}}
    </mj-text>
  </mj-column>
</mj-section>""",
            "description": "Side-by-side content layout",
        },
        "social": {
            "name": "Social Links",
            "block_type": "social",
            "mjml_content": """<mj-section padding="10px 0">
  <mj-column>
    <mj-social font-size="12px" icon-size="24px" mode="horizontal">
      <mj-social-element name="linkedin" href="{{linkedin_url}}" />
      <mj-social-element name="twitter" href="{{twitter_url}}" />
      <mj-social-element name="web" href="{{website_url}}" />
    </mj-social>
  </mj-column>
</mj-section>""",
            "description": "Social media links bar",
        },
    }

    @staticmethod
    def get_all_templates(filters=None, page=1, per_page=50) -> dict:
        return templates_store.read_filtered(filters=filters, page=page, per_page=per_page)

    @staticmethod
    def get_template(template_id: str) -> dict | None:
        return templates_store.read_one(template_id)

    @staticmethod
    def create_template(data: dict) -> dict:
        # Extract variables used
        variables = set()
        for field in ("subject", "html_body", "text_body", "mjml_body"):
            text = data.get(field, "")
            variables.update(re.findall(r"\{\{(\w+)\}\}", text))
        data["variables_used"] = ",".join(sorted(variables))
        data.setdefault("category", "custom")
        data.setdefault("template_type", "html")

        # If MJML body provided, compile to HTML
        if data.get("mjml_body") and not data.get("html_body"):
            compiled = TemplateService.compile_mjml(data["mjml_body"])
            if not compiled.startswith("[Error"):
                data["html_body"] = compiled
                data["template_type"] = "mjml"

        template = templates_store.append(data)
        EventService.log("template", template["id"], "template.created",
                         {"name": data.get("name")})
        return template

    @staticmethod
    def update_template(template_id: str, data: dict) -> dict | None:
        # Re-extract variables
        variables = set()
        for field in ("subject", "html_body", "text_body", "mjml_body"):
            if field in data:
                variables.update(re.findall(r"\{\{(\w+)\}\}", data[field]))
        if variables:
            data["variables_used"] = ",".join(sorted(variables))

        # If MJML body updated, recompile
        if data.get("mjml_body"):
            compiled = TemplateService.compile_mjml(data["mjml_body"])
            if not compiled.startswith("[Error"):
                data["html_body"] = compiled
                data["template_type"] = "mjml"

        return templates_store.update(template_id, data)

    @staticmethod
    def delete_template(template_id: str) -> bool:
        return templates_store.delete(template_id)

    @staticmethod
    def preview_template(template_id: str, sample_lead: dict = None) -> dict:
        """Render a template with sample data."""
        template = templates_store.read_one(template_id)
        if not template:
            return {"error": "Template not found"}

        if not sample_lead:
            sample_lead = {
                "first_name": "John",
                "last_name": "Doe",
                "full_name": "John Doe",
                "email": "john@example.com",
                "position": "CEO",
                "org_name": "Acme Corp",
                "org_industry": "SaaS",
                "country": "United States",
            }

        def replacer(match):
            var_name = match.group(1).strip()
            return sample_lead.get(var_name, f"[{var_name}]")

        rendered_subject = re.sub(r"\{\{(\w+)\}\}", replacer, template.get("subject", ""))
        rendered_html = re.sub(r"\{\{(\w+)\}\}", replacer, template.get("html_body", ""))
        rendered_text = re.sub(r"\{\{(\w+)\}\}", replacer, template.get("text_body", ""))

        return {
            "subject": rendered_subject,
            "html_body": rendered_html,
            "text_body": rendered_text,
            "template_type": template.get("template_type", "html"),
        }

    # ── MJML Compilation ──

    @staticmethod
    def compile_mjml(mjml_source: str) -> str:
        """
        Compile MJML to HTML.
        Tries: 1) npx mjml, 2) mjml CLI, 3) fallback to raw HTML wrapping.
        """
        if not mjml_source or not mjml_source.strip():
            return ""

        # Ensure it's wrapped in <mjml> tags
        if "<mjml>" not in mjml_source:
            mjml_source = f"<mjml><mj-body>{mjml_source}</mj-body></mjml>"

        # Try using npx mjml or mjml CLI
        mjml_path = shutil.which("mjml")
        npx_path = shutil.which("npx")

        for cmd_base in ([mjml_path] if mjml_path else [], [npx_path, "mjml"] if npx_path else []):
            if not cmd_base:
                continue
            try:
                with tempfile.NamedTemporaryFile(mode="w", suffix=".mjml", delete=False) as f:
                    f.write(mjml_source)
                    f.flush()
                    tmp_path = f.name

                result = subprocess.run(
                    cmd_base + [tmp_path, "--stdout"],
                    capture_output=True, text=True, timeout=30,
                )
                os.unlink(tmp_path)

                if result.returncode == 0 and result.stdout.strip():
                    return result.stdout.strip()
            except (subprocess.TimeoutExpired, FileNotFoundError, OSError):
                try:
                    os.unlink(tmp_path)
                except Exception:
                    pass
                continue

        # Fallback: extract content from MJML tags and wrap in basic HTML
        return TemplateService._mjml_fallback(mjml_source)

    @staticmethod
    def _mjml_fallback(mjml_source: str) -> str:
        """Basic fallback: convert MJML to simple HTML email."""
        # Extract text content from mj-text tags
        texts = re.findall(r'<mj-text[^>]*>(.*?)</mj-text>', mjml_source, re.DOTALL)
        # Extract button content
        buttons = re.findall(r'<mj-button[^>]*href="([^"]*)"[^>]*>(.*?)</mj-button>', mjml_source, re.DOTALL)
        # Extract image sources
        images = re.findall(r'<mj-image[^>]*src="([^"]*)"[^>]*/?\s*>', mjml_source)

        html_parts = ['<!DOCTYPE html><html><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1.0"></head><body style="margin:0;padding:0;font-family:Arial,sans-serif;">']
        html_parts.append('<table width="100%" cellpadding="0" cellspacing="0" style="max-width:600px;margin:0 auto;">')

        for img in images:
            html_parts.append(f'<tr><td style="padding:10px;"><img src="{img}" style="max-width:100%;height:auto;" /></td></tr>')

        for text in texts:
            html_parts.append(f'<tr><td style="padding:10px 20px;font-size:14px;line-height:1.6;color:#374151;">{text}</td></tr>')

        for href, label in buttons:
            html_parts.append(f'<tr><td style="padding:10px 20px;"><a href="{href}" style="display:inline-block;padding:12px 24px;background-color:#6366f1;color:#ffffff;text-decoration:none;border-radius:8px;font-size:14px;">{label}</a></td></tr>')

        html_parts.append('</table></body></html>')
        return "\n".join(html_parts)

    # ── AI Section Prompts ──

    @staticmethod
    def get_section_prompts(template_id: str) -> list[dict]:
        """Get AI section prompts for a template."""
        template = templates_store.read_one(template_id)
        if not template:
            return []
        try:
            return json.loads(template.get("ai_section_prompts_json", "[]"))
        except (json.JSONDecodeError, TypeError):
            return []

    @staticmethod
    def save_section_prompts(template_id: str, prompts: list[dict]) -> bool:
        """Save AI section prompts for a template."""
        return templates_store.update(template_id, {
            "ai_section_prompts_json": json.dumps(prompts),
        }) is not None

    # ── Block Library ──

    @staticmethod
    def get_block_library() -> list[dict]:
        """Get all template blocks from the library."""
        stored = template_blocks_store.read_all()
        if stored:
            return stored

        # Return defaults if no custom blocks exist
        return [
            {"id": key, "name": v["name"], "block_type": v["block_type"],
             "mjml_content": v["mjml_content"], "description": v["description"]}
            for key, v in TemplateService.DEFAULT_BLOCKS.items()
        ]

    @staticmethod
    def get_block(block_id: str) -> dict | None:
        """Get a specific template block."""
        stored = template_blocks_store.read_one(block_id)
        if stored:
            return stored
        return TemplateService.DEFAULT_BLOCKS.get(block_id)

    # ── Email Library (Pre-designed Templates) ──

    LIBRARY_TEMPLATES = [
        {
            "id": "lib-cold-saas-intro",
            "name": "SaaS Cold Outreach",
            "category": "cold_outreach",
            "template_type": "mjml",
            "subject": "Quick question about {{org_name}}'s growth, {{first_name}}",
            "description": "Clean, professional cold email for SaaS companies. Minimal design with a clear CTA.",
            "mjml_body": """<mjml>
  <mj-body background-color="#f4f4f5">
    <mj-section background-color="#ffffff" padding="30px 40px" border-radius="12px">
      <mj-column>
        <mj-text font-size="15px" color="#18181b" line-height="1.7" font-family="Arial, sans-serif">
          Hi {{first_name}},
        </mj-text>
        <mj-text font-size="15px" color="#3f3f46" line-height="1.7" font-family="Arial, sans-serif">
          I noticed {{org_name}} is growing fast in the {{org_industry}} space — congrats on the momentum.
        </mj-text>
        <mj-text font-size="15px" color="#3f3f46" line-height="1.7" font-family="Arial, sans-serif">
          I work with companies like yours to help them [specific value prop]. We recently helped a similar company [brief result].
        </mj-text>
        <mj-text font-size="15px" color="#3f3f46" line-height="1.7" font-family="Arial, sans-serif">
          Would it make sense to chat for 15 minutes this week?
        </mj-text>
        <mj-button background-color="#6366f1" color="#ffffff" font-size="14px" border-radius="8px" padding="12px 28px" href="{{cta_url}}" font-family="Arial, sans-serif">
          Book a Quick Call
        </mj-button>
        <mj-text font-size="14px" color="#71717a" line-height="1.6" font-family="Arial, sans-serif" padding-top="20px">
          Best,<br/>{{sender_name}}<br/>{{sender_title}}
        </mj-text>
      </mj-column>
    </mj-section>
  </mj-body>
</mjml>""",
            "html_body": """<!DOCTYPE html><html><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1.0"></head>
<body style="margin:0;padding:20px;background:#f4f4f5;font-family:Arial,sans-serif;">
<table width="100%" cellpadding="0" cellspacing="0" style="max-width:600px;margin:0 auto;background:#fff;border-radius:12px;padding:30px 40px;">
<tr><td style="font-size:15px;color:#18181b;line-height:1.7;padding-bottom:10px;">Hi {{first_name}},</td></tr>
<tr><td style="font-size:15px;color:#3f3f46;line-height:1.7;padding-bottom:10px;">I noticed {{org_name}} is growing fast in the {{org_industry}} space — congrats on the momentum.</td></tr>
<tr><td style="font-size:15px;color:#3f3f46;line-height:1.7;padding-bottom:10px;">I work with companies like yours to help them [specific value prop]. We recently helped a similar company [brief result].</td></tr>
<tr><td style="font-size:15px;color:#3f3f46;line-height:1.7;padding-bottom:15px;">Would it make sense to chat for 15 minutes this week?</td></tr>
<tr><td style="padding-bottom:20px;"><a href="{{cta_url}}" style="display:inline-block;padding:12px 28px;background:#6366f1;color:#fff;text-decoration:none;border-radius:8px;font-size:14px;">Book a Quick Call</a></td></tr>
<tr><td style="font-size:14px;color:#71717a;line-height:1.6;padding-top:10px;">Best,<br/>{{sender_name}}<br/>{{sender_title}}</td></tr>
</table></body></html>""",
            "text_body": "Hi {{first_name}},\n\nI noticed {{org_name}} is growing fast in the {{org_industry}} space — congrats on the momentum.\n\nI work with companies like yours to help them [specific value prop]. We recently helped a similar company [brief result].\n\nWould it make sense to chat for 15 minutes this week?\n\nBest,\n{{sender_name}}\n{{sender_title}}",
        },
        {
            "id": "lib-follow-up-gentle",
            "name": "Gentle Follow-Up",
            "category": "follow_up",
            "template_type": "mjml",
            "subject": "Following up, {{first_name}}",
            "description": "Soft follow-up email that doesn't feel pushy. Great for 3-5 day follow-ups.",
            "mjml_body": """<mjml>
  <mj-body background-color="#fafaf9">
    <mj-section background-color="#ffffff" padding="30px 40px" border-radius="12px">
      <mj-column>
        <mj-text font-size="15px" color="#18181b" line-height="1.7" font-family="Arial, sans-serif">
          Hi {{first_name}},
        </mj-text>
        <mj-text font-size="15px" color="#3f3f46" line-height="1.7" font-family="Arial, sans-serif">
          I wanted to circle back on my previous email. I know things get busy, so no worries if the timing isn't right.
        </mj-text>
        <mj-text font-size="15px" color="#3f3f46" line-height="1.7" font-family="Arial, sans-serif">
          I genuinely think we could help {{org_name}} with [specific challenge]. Happy to share a quick case study if that would be useful.
        </mj-text>
        <mj-text font-size="15px" color="#3f3f46" line-height="1.7" font-family="Arial, sans-serif">
          Either way, I appreciate your time.
        </mj-text>
        <mj-text font-size="14px" color="#71717a" line-height="1.6" font-family="Arial, sans-serif" padding-top="15px">
          Cheers,<br/>{{sender_name}}
        </mj-text>
      </mj-column>
    </mj-section>
  </mj-body>
</mjml>""",
            "html_body": """<!DOCTYPE html><html><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1.0"></head>
<body style="margin:0;padding:20px;background:#fafaf9;font-family:Arial,sans-serif;">
<table width="100%" cellpadding="0" cellspacing="0" style="max-width:600px;margin:0 auto;background:#fff;border-radius:12px;padding:30px 40px;">
<tr><td style="font-size:15px;color:#18181b;line-height:1.7;padding-bottom:10px;">Hi {{first_name}},</td></tr>
<tr><td style="font-size:15px;color:#3f3f46;line-height:1.7;padding-bottom:10px;">I wanted to circle back on my previous email. I know things get busy, so no worries if the timing isn't right.</td></tr>
<tr><td style="font-size:15px;color:#3f3f46;line-height:1.7;padding-bottom:10px;">I genuinely think we could help {{org_name}} with [specific challenge]. Happy to share a quick case study if that would be useful.</td></tr>
<tr><td style="font-size:15px;color:#3f3f46;line-height:1.7;padding-bottom:15px;">Either way, I appreciate your time.</td></tr>
<tr><td style="font-size:14px;color:#71717a;line-height:1.6;padding-top:10px;">Cheers,<br/>{{sender_name}}</td></tr>
</table></body></html>""",
            "text_body": "Hi {{first_name}},\n\nI wanted to circle back on my previous email. I know things get busy, so no worries if the timing isn't right.\n\nI genuinely think we could help {{org_name}} with [specific challenge]. Happy to share a quick case study if that would be useful.\n\nEither way, I appreciate your time.\n\nCheers,\n{{sender_name}}",
        },
        {
            "id": "lib-cold-bold-value",
            "name": "Bold Value Proposition",
            "category": "cold_outreach",
            "template_type": "mjml",
            "subject": "{{org_name}} could save 40% on {{pain_point}}",
            "description": "High-impact cold email with bold design, leading with a strong value proposition and social proof.",
            "mjml_body": """<mjml>
  <mj-body background-color="#18181b">
    <mj-section background-color="#18181b" padding="20px 0">
      <mj-column>
        <mj-text font-size="11px" color="#a1a1aa" letter-spacing="2px" text-transform="uppercase" font-family="Arial, sans-serif" align="center">
          Exclusive for {{org_industry}} Leaders
        </mj-text>
      </mj-column>
    </mj-section>
    <mj-section background-color="#ffffff" padding="40px" border-radius="16px">
      <mj-column>
        <mj-text font-size="22px" color="#18181b" font-weight="bold" line-height="1.3" font-family="Arial, sans-serif">
          What if {{org_name}} could cut costs by 40%?
        </mj-text>
        <mj-divider border-color="#6366f1" border-width="3px" padding="15px 0" width="60px" />
        <mj-text font-size="15px" color="#52525b" line-height="1.7" font-family="Arial, sans-serif">
          {{first_name}}, companies in {{org_industry}} are leaving money on the table. Our platform has helped 200+ companies like yours achieve:
        </mj-text>
        <mj-text font-size="15px" color="#18181b" line-height="2" font-family="Arial, sans-serif" padding-left="20px">
          ✅ 40% reduction in operational costs<br/>
          ✅ 3x faster time-to-market<br/>
          ✅ 95% customer satisfaction rate
        </mj-text>
        <mj-button background-color="#18181b" color="#ffffff" font-size="15px" border-radius="10px" padding="14px 32px" href="{{cta_url}}" font-family="Arial, sans-serif" inner-padding="14px 32px">
          See How It Works →
        </mj-button>
        <mj-text font-size="13px" color="#a1a1aa" line-height="1.6" font-family="Arial, sans-serif" padding-top="20px" align="center">
          No commitment required · 15-minute demo · Cancel anytime
        </mj-text>
      </mj-column>
    </mj-section>
    <mj-section padding="15px 0">
      <mj-column>
        <mj-text font-size="12px" color="#71717a" font-family="Arial, sans-serif" align="center">
          {{sender_name}} · {{sender_title}}
        </mj-text>
      </mj-column>
    </mj-section>
  </mj-body>
</mjml>""",
            "html_body": """<!DOCTYPE html><html><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1.0"></head>
<body style="margin:0;padding:20px;background:#18181b;font-family:Arial,sans-serif;">
<table width="100%" cellpadding="0" cellspacing="0" style="max-width:600px;margin:0 auto;">
<tr><td style="text-align:center;padding:20px 0;font-size:11px;color:#a1a1aa;letter-spacing:2px;text-transform:uppercase;">Exclusive for {{org_industry}} Leaders</td></tr>
<tr><td style="background:#fff;border-radius:16px;padding:40px;">
<h1 style="font-size:22px;color:#18181b;margin:0 0 15px;">What if {{org_name}} could cut costs by 40%?</h1>
<div style="width:60px;height:3px;background:#6366f1;margin:15px 0;"></div>
<p style="font-size:15px;color:#52525b;line-height:1.7;">{{first_name}}, companies in {{org_industry}} are leaving money on the table. Our platform has helped 200+ companies like yours achieve:</p>
<p style="font-size:15px;color:#18181b;line-height:2;padding-left:20px;">✅ 40% reduction in operational costs<br/>✅ 3x faster time-to-market<br/>✅ 95% customer satisfaction rate</p>
<p style="padding:15px 0;"><a href="{{cta_url}}" style="display:inline-block;padding:14px 32px;background:#18181b;color:#fff;text-decoration:none;border-radius:10px;font-size:15px;">See How It Works →</a></p>
<p style="font-size:13px;color:#a1a1aa;text-align:center;">No commitment required · 15-minute demo · Cancel anytime</p>
</td></tr>
<tr><td style="text-align:center;padding:15px 0;font-size:12px;color:#71717a;">{{sender_name}} · {{sender_title}}</td></tr>
</table></body></html>""",
            "text_body": "EXCLUSIVE FOR {{org_industry}} LEADERS\n\nWhat if {{org_name}} could cut costs by 40%?\n\n{{first_name}}, companies in {{org_industry}} are leaving money on the table. Our platform has helped 200+ companies like yours achieve:\n\n✅ 40% reduction in operational costs\n✅ 3x faster time-to-market\n✅ 95% customer satisfaction rate\n\nSee how it works: {{cta_url}}\n\nNo commitment required · 15-minute demo · Cancel anytime\n\n{{sender_name}} · {{sender_title}}",
        },
        {
            "id": "lib-nurture-value-add",
            "name": "Value-Add Nurture",
            "category": "nurture",
            "template_type": "mjml",
            "subject": "Thought you'd find this useful, {{first_name}}",
            "description": "Share valuable content to nurture leads without being salesy. Great for building trust.",
            "mjml_body": """<mjml>
  <mj-body background-color="#f0fdf4">
    <mj-section background-color="#ffffff" padding="30px 40px" border-radius="12px">
      <mj-column>
        <mj-text font-size="15px" color="#18181b" line-height="1.7" font-family="Arial, sans-serif">
          Hey {{first_name}},
        </mj-text>
        <mj-text font-size="15px" color="#3f3f46" line-height="1.7" font-family="Arial, sans-serif">
          I came across something that made me think of {{org_name}} and wanted to share it with you.
        </mj-text>
        <mj-section background-color="#f0fdf4" padding="20px" border-radius="8px">
          <mj-column>
            <mj-text font-size="14px" color="#166534" font-weight="bold" font-family="Arial, sans-serif">
              📊 [Resource Title]
            </mj-text>
            <mj-text font-size="14px" color="#3f3f46" line-height="1.6" font-family="Arial, sans-serif">
              [Brief description of the resource and why it's relevant to their industry/role]
            </mj-text>
            <mj-button background-color="#16a34a" color="#ffffff" font-size="13px" border-radius="8px" padding="10px 24px" href="{{resource_url}}" font-family="Arial, sans-serif">
              Read the Full Report
            </mj-button>
          </mj-column>
        </mj-section>
        <mj-text font-size="15px" color="#3f3f46" line-height="1.7" font-family="Arial, sans-serif">
          No strings attached — just thought it could be helpful for what you're working on at {{org_name}}.
        </mj-text>
        <mj-text font-size="14px" color="#71717a" line-height="1.6" font-family="Arial, sans-serif" padding-top="15px">
          Best,<br/>{{sender_name}}
        </mj-text>
      </mj-column>
    </mj-section>
  </mj-body>
</mjml>""",
            "html_body": """<!DOCTYPE html><html><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1.0"></head>
<body style="margin:0;padding:20px;background:#f0fdf4;font-family:Arial,sans-serif;">
<table width="100%" cellpadding="0" cellspacing="0" style="max-width:600px;margin:0 auto;background:#fff;border-radius:12px;padding:30px 40px;">
<tr><td style="font-size:15px;color:#18181b;line-height:1.7;padding-bottom:10px;">Hey {{first_name}},</td></tr>
<tr><td style="font-size:15px;color:#3f3f46;line-height:1.7;padding-bottom:15px;">I came across something that made me think of {{org_name}} and wanted to share it with you.</td></tr>
<tr><td style="background:#f0fdf4;border-radius:8px;padding:20px;margin-bottom:15px;">
<p style="font-size:14px;color:#166534;font-weight:bold;margin:0 0 8px;">📊 [Resource Title]</p>
<p style="font-size:14px;color:#3f3f46;line-height:1.6;margin:0 0 12px;">[Brief description of the resource]</p>
<a href="{{resource_url}}" style="display:inline-block;padding:10px 24px;background:#16a34a;color:#fff;text-decoration:none;border-radius:8px;font-size:13px;">Read the Full Report</a>
</td></tr>
<tr><td style="font-size:15px;color:#3f3f46;line-height:1.7;padding:15px 0;">No strings attached — just thought it could be helpful for what you're working on at {{org_name}}.</td></tr>
<tr><td style="font-size:14px;color:#71717a;line-height:1.6;">Best,<br/>{{sender_name}}</td></tr>
</table></body></html>""",
            "text_body": "Hey {{first_name}},\n\nI came across something that made me think of {{org_name}} and wanted to share it with you.\n\n📊 [Resource Title]\n[Brief description of the resource]\n\nRead the full report: {{resource_url}}\n\nNo strings attached — just thought it could be helpful for what you're working on at {{org_name}}.\n\nBest,\n{{sender_name}}",
        },
        {
            "id": "lib-announcement-product",
            "name": "Product Announcement",
            "category": "announcement",
            "template_type": "mjml",
            "subject": "🚀 Big news: We just launched something for {{org_industry}}",
            "description": "Eye-catching product announcement with feature highlights and a strong CTA.",
            "mjml_body": """<mjml>
  <mj-body background-color="#eef2ff">
    <mj-section background-color="#4f46e5" padding="30px 40px" border-radius="16px 16px 0 0">
      <mj-column>
        <mj-text font-size="12px" color="#c7d2fe" letter-spacing="1px" text-transform="uppercase" font-family="Arial, sans-serif">
          Product Update
        </mj-text>
        <mj-text font-size="24px" color="#ffffff" font-weight="bold" line-height="1.3" font-family="Arial, sans-serif">
          Introducing [Product Name] 2.0
        </mj-text>
        <mj-text font-size="15px" color="#e0e7ff" line-height="1.6" font-family="Arial, sans-serif">
          The features you've been asking for are finally here.
        </mj-text>
      </mj-column>
    </mj-section>
    <mj-section background-color="#ffffff" padding="30px 40px" border-radius="0 0 16px 16px">
      <mj-column>
        <mj-text font-size="15px" color="#18181b" line-height="1.7" font-family="Arial, sans-serif">
          Hi {{first_name}},
        </mj-text>
        <mj-text font-size="15px" color="#3f3f46" line-height="1.7" font-family="Arial, sans-serif">
          We've been working hard, and today we're excited to share what's new:
        </mj-text>
        <mj-text font-size="15px" color="#18181b" line-height="2.2" font-family="Arial, sans-serif" padding-left="10px">
          ⚡ <strong>Feature 1</strong> — Brief description<br/>
          🎯 <strong>Feature 2</strong> — Brief description<br/>
          📈 <strong>Feature 3</strong> — Brief description
        </mj-text>
        <mj-button background-color="#4f46e5" color="#ffffff" font-size="15px" border-radius="10px" padding="14px 32px" href="{{cta_url}}" font-family="Arial, sans-serif">
          Explore What's New
        </mj-button>
        <mj-text font-size="14px" color="#71717a" line-height="1.6" font-family="Arial, sans-serif" padding-top="15px">
          — The {{sender_name}} Team
        </mj-text>
      </mj-column>
    </mj-section>
  </mj-body>
</mjml>""",
            "html_body": """<!DOCTYPE html><html><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1.0"></head>
<body style="margin:0;padding:20px;background:#eef2ff;font-family:Arial,sans-serif;">
<table width="100%" cellpadding="0" cellspacing="0" style="max-width:600px;margin:0 auto;">
<tr><td style="background:#4f46e5;border-radius:16px 16px 0 0;padding:30px 40px;">
<p style="font-size:12px;color:#c7d2fe;letter-spacing:1px;text-transform:uppercase;margin:0 0 8px;">Product Update</p>
<h1 style="font-size:24px;color:#fff;margin:0 0 10px;">Introducing [Product Name] 2.0</h1>
<p style="font-size:15px;color:#e0e7ff;margin:0;">The features you've been asking for are finally here.</p>
</td></tr>
<tr><td style="background:#fff;border-radius:0 0 16px 16px;padding:30px 40px;">
<p style="font-size:15px;color:#18181b;line-height:1.7;">Hi {{first_name}},</p>
<p style="font-size:15px;color:#3f3f46;line-height:1.7;">We've been working hard, and today we're excited to share what's new:</p>
<p style="font-size:15px;color:#18181b;line-height:2.2;padding-left:10px;">⚡ <strong>Feature 1</strong> — Brief description<br/>🎯 <strong>Feature 2</strong> — Brief description<br/>📈 <strong>Feature 3</strong> — Brief description</p>
<p style="padding:15px 0;"><a href="{{cta_url}}" style="display:inline-block;padding:14px 32px;background:#4f46e5;color:#fff;text-decoration:none;border-radius:10px;font-size:15px;">Explore What's New</a></p>
<p style="font-size:14px;color:#71717a;">— The {{sender_name}} Team</p>
</td></tr></table></body></html>""",
            "text_body": "PRODUCT UPDATE\n\nIntroducing [Product Name] 2.0\nThe features you've been asking for are finally here.\n\nHi {{first_name}},\n\nWe've been working hard, and today we're excited to share what's new:\n\n⚡ Feature 1 — Brief description\n🎯 Feature 2 — Brief description\n📈 Feature 3 — Brief description\n\nExplore what's new: {{cta_url}}\n\n— The {{sender_name}} Team",
        },
        {
            "id": "lib-event-webinar",
            "name": "Webinar Invitation",
            "category": "event",
            "template_type": "mjml",
            "subject": "You're invited: [Webinar Topic] — {{first_name}}",
            "description": "Professional webinar invitation with date/time details and registration CTA.",
            "mjml_body": """<mjml>
  <mj-body background-color="#faf5ff">
    <mj-section background-color="#ffffff" padding="30px 40px" border-radius="12px">
      <mj-column>
        <mj-text font-size="11px" color="#7c3aed" letter-spacing="1.5px" text-transform="uppercase" font-family="Arial, sans-serif">
          📅 You're Invited
        </mj-text>
        <mj-text font-size="20px" color="#18181b" font-weight="bold" line-height="1.3" font-family="Arial, sans-serif">
          [Webinar Title]: How to [Achieve Outcome]
        </mj-text>
        <mj-divider border-color="#e5e7eb" border-width="1px" padding="10px 0" />
        <mj-text font-size="15px" color="#3f3f46" line-height="1.7" font-family="Arial, sans-serif">
          Hi {{first_name}},
        </mj-text>
        <mj-text font-size="15px" color="#3f3f46" line-height="1.7" font-family="Arial, sans-serif">
          Join us for a live session where we'll cover [topic description]. Perfect for {{position}}s in {{org_industry}}.
        </mj-text>
        <mj-section background-color="#faf5ff" padding="15px 20px" border-radius="8px">
          <mj-column>
            <mj-text font-size="14px" color="#18181b" font-family="Arial, sans-serif" line-height="1.8">
              📅 <strong>Date:</strong> [Date]<br/>
              🕐 <strong>Time:</strong> [Time] EST<br/>
              ⏱️ <strong>Duration:</strong> 45 minutes<br/>
              🎤 <strong>Speaker:</strong> [Speaker Name], [Title]
            </mj-text>
          </mj-column>
        </mj-section>
        <mj-button background-color="#7c3aed" color="#ffffff" font-size="15px" border-radius="10px" padding="14px 32px" href="{{cta_url}}" font-family="Arial, sans-serif">
          Reserve Your Spot
        </mj-button>
        <mj-text font-size="13px" color="#a1a1aa" font-family="Arial, sans-serif" align="center">
          Can't make it live? Register anyway and we'll send the recording.
        </mj-text>
      </mj-column>
    </mj-section>
  </mj-body>
</mjml>""",
            "html_body": """<!DOCTYPE html><html><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1.0"></head>
<body style="margin:0;padding:20px;background:#faf5ff;font-family:Arial,sans-serif;">
<table width="100%" cellpadding="0" cellspacing="0" style="max-width:600px;margin:0 auto;background:#fff;border-radius:12px;padding:30px 40px;">
<tr><td style="font-size:11px;color:#7c3aed;letter-spacing:1.5px;text-transform:uppercase;">📅 You're Invited</td></tr>
<tr><td style="font-size:20px;color:#18181b;font-weight:bold;line-height:1.3;padding:10px 0;">[Webinar Title]: How to [Achieve Outcome]</td></tr>
<tr><td style="border-top:1px solid #e5e7eb;padding:15px 0;font-size:15px;color:#3f3f46;line-height:1.7;">Hi {{first_name}},</td></tr>
<tr><td style="font-size:15px;color:#3f3f46;line-height:1.7;padding-bottom:15px;">Join us for a live session where we'll cover [topic description]. Perfect for {{position}}s in {{org_industry}}.</td></tr>
<tr><td style="background:#faf5ff;border-radius:8px;padding:15px 20px;font-size:14px;color:#18181b;line-height:1.8;">📅 <strong>Date:</strong> [Date]<br/>🕐 <strong>Time:</strong> [Time] EST<br/>⏱️ <strong>Duration:</strong> 45 minutes<br/>🎤 <strong>Speaker:</strong> [Speaker Name], [Title]</td></tr>
<tr><td style="padding:20px 0;text-align:center;"><a href="{{cta_url}}" style="display:inline-block;padding:14px 32px;background:#7c3aed;color:#fff;text-decoration:none;border-radius:10px;font-size:15px;">Reserve Your Spot</a></td></tr>
<tr><td style="font-size:13px;color:#a1a1aa;text-align:center;">Can't make it live? Register anyway and we'll send the recording.</td></tr>
</table></body></html>""",
            "text_body": "📅 YOU'RE INVITED\n\n[Webinar Title]: How to [Achieve Outcome]\n\nHi {{first_name}},\n\nJoin us for a live session where we'll cover [topic description]. Perfect for {{position}}s in {{org_industry}}.\n\n📅 Date: [Date]\n🕐 Time: [Time] EST\n⏱️ Duration: 45 minutes\n🎤 Speaker: [Speaker Name], [Title]\n\nReserve your spot: {{cta_url}}\n\nCan't make it live? Register anyway and we'll send the recording.",
        },
        {
            "id": "lib-cold-breakup",
            "name": "Breakup Email",
            "category": "follow_up",
            "template_type": "html",
            "subject": "Should I close your file, {{first_name}}?",
            "description": "Final follow-up 'breakup' email. Creates urgency through the fear of missing out.",
            "mjml_body": "",
            "html_body": """<!DOCTYPE html><html><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1.0"></head>
<body style="margin:0;padding:20px;background:#fff;font-family:Arial,sans-serif;">
<table width="100%" cellpadding="0" cellspacing="0" style="max-width:560px;margin:0 auto;">
<tr><td style="font-size:15px;color:#18181b;line-height:1.7;padding-bottom:10px;">Hi {{first_name}},</td></tr>
<tr><td style="font-size:15px;color:#3f3f46;line-height:1.7;padding-bottom:10px;">I've reached out a few times and haven't heard back, which is totally fine — I know you're busy running things at {{org_name}}.</td></tr>
<tr><td style="font-size:15px;color:#3f3f46;line-height:1.7;padding-bottom:10px;">I don't want to be a pest, so this will be my last email. But before I go, I wanted to leave you with this:</td></tr>
<tr><td style="font-size:15px;color:#18181b;line-height:1.7;padding:15px 20px;background:#fef2f2;border-left:3px solid #ef4444;border-radius:0 8px 8px 0;margin-bottom:15px;">Companies like {{org_name}} in {{org_industry}} are seeing [specific result] with our solution. If that ever becomes a priority, my door is always open.</td></tr>
<tr><td style="font-size:15px;color:#3f3f46;line-height:1.7;padding:15px 0;">Wishing you and the team all the best.</td></tr>
<tr><td style="font-size:14px;color:#71717a;line-height:1.6;">{{sender_name}}<br/><a href="mailto:{{sender_email}}" style="color:#6366f1;">{{sender_email}}</a></td></tr>
</table></body></html>""",
            "text_body": "Hi {{first_name}},\n\nI've reached out a few times and haven't heard back, which is totally fine — I know you're busy running things at {{org_name}}.\n\nI don't want to be a pest, so this will be my last email. But before I go, I wanted to leave you with this:\n\nCompanies like {{org_name}} in {{org_industry}} are seeing [specific result] with our solution. If that ever becomes a priority, my door is always open.\n\nWishing you and the team all the best.\n\n{{sender_name}}\n{{sender_email}}",
        },
        {
            "id": "lib-cold-question",
            "name": "Curiosity Question",
            "category": "cold_outreach",
            "template_type": "html",
            "subject": "Quick question about {{org_name}}",
            "description": "Ultra-short cold email that leads with a question. High open and reply rates.",
            "mjml_body": "",
            "html_body": """<!DOCTYPE html><html><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1.0"></head>
<body style="margin:0;padding:20px;background:#fff;font-family:Arial,sans-serif;">
<table width="100%" cellpadding="0" cellspacing="0" style="max-width:560px;margin:0 auto;">
<tr><td style="font-size:15px;color:#18181b;line-height:1.7;padding-bottom:10px;">{{first_name}},</td></tr>
<tr><td style="font-size:15px;color:#3f3f46;line-height:1.7;padding-bottom:10px;">Are you the right person to talk to about [topic] at {{org_name}}?</td></tr>
<tr><td style="font-size:15px;color:#3f3f46;line-height:1.7;padding-bottom:10px;">If so, I'd love 10 minutes of your time. If not, could you point me in the right direction?</td></tr>
<tr><td style="font-size:14px;color:#71717a;line-height:1.6;padding-top:10px;">Thanks,<br/>{{sender_name}}</td></tr>
</table></body></html>""",
            "text_body": "{{first_name}},\n\nAre you the right person to talk to about [topic] at {{org_name}}?\n\nIf so, I'd love 10 minutes of your time. If not, could you point me in the right direction?\n\nThanks,\n{{sender_name}}",
        },
    ]

    @classmethod
    def get_library_templates(cls, category: str = None) -> list[dict]:
        """Get all pre-designed library templates, optionally filtered by category."""
        templates = cls.LIBRARY_TEMPLATES
        if category and category != "all":
            templates = [t for t in templates if t.get("category") == category]
        return templates

    @classmethod
    def get_library_template(cls, template_id: str) -> dict | None:
        """Get a specific library template by ID."""
        for t in cls.LIBRARY_TEMPLATES:
            if t["id"] == template_id:
                return t
        return None

    @classmethod
    def clone_library_template(cls, template_id: str, business_id: str = "") -> dict | None:
        """Clone a library template into the user's templates."""
        lib_template = cls.get_library_template(template_id)
        if not lib_template:
            return None

        data = {
            "name": lib_template["name"],
            "subject": lib_template["subject"],
            "category": lib_template["category"],
            "template_type": lib_template["template_type"],
            "html_body": lib_template.get("html_body", ""),
            "mjml_body": lib_template.get("mjml_body", ""),
            "text_body": lib_template.get("text_body", ""),
        }
        if business_id:
            data["business_id"] = business_id

        return cls.create_template(data)
