"""
AI Service — Central hub for all AI-powered features.
Wraps core_logic/kiro_chat.py (Claude via Kiro proxy).
"""

import json
import sys
import os

# Add core_logic to path so we can import directly
sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "core_logic"))

from services.event_service import EventService

# Try to import call_kiro; if it fails (e.g. missing API key), provide a fallback
try:
    from kiro_chat import call_kiro
except Exception:
    def call_kiro(prompt, system_prompt=None, **kwargs):
        return "[AI service unavailable — KIRO_API_KEY not set]"


class AIService:
    """AI-powered features via Kiro/Claude."""

    # ── Core Chat ──

    @staticmethod
    def chat(prompt: str, system_prompt: str = None) -> str:
        """Call Claude via Kiro proxy."""
        try:
            result = call_kiro(prompt, system_prompt=system_prompt)
            return result or "[No response from AI]"
        except Exception as e:
            EventService.log_error("kiro_chat", "chat_failed", str(e))
            return f"[AI Error: {e}]"

    @staticmethod
    def _parse_json_response(text: str) -> dict:
        """Parse JSON from AI response, handling markdown code fences."""
        if not text:
            return {}
        text = text.strip()
        if text.startswith("```"):
            lines = text.split("\n")
            lines = [l for l in lines if not l.strip().startswith("```")]
            text = "\n".join(lines)
        try:
            return json.loads(text)
        except (json.JSONDecodeError, TypeError):
            import re
            match = re.search(r'\{[^{}]*(?:\{[^{}]*\}[^{}]*)*\}', text, re.DOTALL)
            if match:
                try:
                    return json.loads(match.group())
                except json.JSONDecodeError:
                    pass
            return {"raw_text": text}

    # ── Lead Intelligence ──

    @staticmethod
    def generate_lead_summary(lead: dict, blocks: list = None) -> str:
        """Generate an AI summary for a lead."""
        context_parts = [
            f"Name: {lead.get('full_name', 'Unknown')}",
            f"Position: {lead.get('position', 'N/A')}",
            f"Company: {lead.get('org_name', 'N/A')}",
            f"Industry: {lead.get('org_industry', 'N/A')}",
            f"Location: {lead.get('city', '')}, {lead.get('country', '')}",
            f"Email: {lead.get('email', 'N/A')}",
        ]

        if blocks:
            for block in blocks[:3]:
                context_parts.append(f"\n--- {block.get('title', 'Block')} ---")
                content = block.get("content", "")[:500]
                context_parts.append(content)

        context = "\n".join(context_parts)
        prompt = (
            f"Based on the following lead information, write a concise professional "
            f"summary (2-3 sentences) that would help a sales rep understand who this "
            f"person is and how to approach them:\n\n{context}"
        )

        return AIService.chat(prompt, system_prompt="You are a B2B sales intelligence assistant.")

    @staticmethod
    def analyze_lead_deep(lead: dict, blocks: list = None) -> dict:
        """Deep AI analysis of a lead — returns multiple analysis blocks."""
        context_parts = [
            f"Name: {lead.get('full_name', 'Unknown')}",
            f"Position: {lead.get('position', 'N/A')}",
            f"Company: {lead.get('org_name', 'N/A')}",
            f"Industry: {lead.get('org_industry', 'N/A')}",
            f"Company Size: {lead.get('org_size', 'N/A')}",
            f"Company Description: {lead.get('org_description', 'N/A')}",
            f"Specialities: {lead.get('org_specialities', 'N/A')}",
            f"Location: {lead.get('city', '')}, {lead.get('state', '')}, {lead.get('country', '')}",
            f"Seniority: {lead.get('seniority', 'N/A')}",
            f"Function: {lead.get('functional', 'N/A')}",
        ]

        if blocks:
            for block in blocks:
                context_parts.append(f"\n--- {block.get('title', 'Block')} ({block.get('block_type', '')}) ---")
                content = block.get("content", "")[:1000]
                context_parts.append(content)

        context = "\n".join(context_parts)

        prompt = f"""Analyze this lead in depth and return a JSON object with these keys:

{{
  "company_summary": "2-3 sentence summary of the company and what they do",
  "pain_points": ["list of 3-5 likely pain points based on their industry and role"],
  "recommended_approach": "How to best approach this person — tone, angle, what to emphasize",
  "personalization_hooks": ["list of 3-5 specific things to mention in outreach emails"],
  "lead_score": 1-100 score based on how promising this lead is,
  "score_reasoning": "Brief explanation of the score"
}}

Lead data:
{context}"""

        result = AIService.chat(prompt, system_prompt=(
            "You are an expert B2B sales intelligence analyst. "
            "Return ONLY valid JSON, no markdown formatting."
        ))

        parsed = AIService._parse_json_response(result)
        if "raw_text" in parsed and len(parsed) == 1:
            return {
                "company_summary": parsed["raw_text"][:500],
                "pain_points": [],
                "recommended_approach": "",
                "personalization_hooks": [],
                "lead_score": 50,
                "score_reasoning": "Could not fully analyze",
            }
        return parsed

    @staticmethod
    def generate_pain_points(lead: dict, blocks: list = None) -> list[str]:
        """Generate likely pain points for a lead."""
        analysis = AIService.analyze_lead_deep(lead, blocks)
        return analysis.get("pain_points", [])

    @staticmethod
    def generate_personalization_hooks(lead: dict, blocks: list = None) -> list[str]:
        """Generate personalization hooks for outreach."""
        analysis = AIService.analyze_lead_deep(lead, blocks)
        return analysis.get("personalization_hooks", [])

    @staticmethod
    def score_lead(lead: dict, blocks: list = None) -> dict:
        """AI-powered lead scoring."""
        analysis = AIService.analyze_lead_deep(lead, blocks)
        return {
            "score": analysis.get("lead_score", 50),
            "reasoning": analysis.get("score_reasoning", ""),
        }

    # ── Email Composition ──

    @staticmethod
    def generate_email_draft(lead: dict, template: dict, context: str = "") -> dict:
        """AI-personalize an email for a specific lead."""
        prompt = (
            f"Write a personalized cold outreach email for:\n"
            f"- Name: {lead.get('full_name', 'there')}\n"
            f"- Position: {lead.get('position', 'Professional')}\n"
            f"- Company: {lead.get('org_name', 'their company')}\n"
            f"- Industry: {lead.get('org_industry', '')}\n"
            f"\nTemplate subject: {template.get('subject', '')}\n"
            f"Template body guidelines: {template.get('text_body', '')}\n"
            f"\nAdditional context: {context}\n"
            f"\nReturn ONLY a JSON object with keys: subject, html_body, text_body"
        )

        result = AIService.chat(prompt, system_prompt="You are an expert B2B email copywriter.")
        parsed = AIService._parse_json_response(result)
        if "subject" not in parsed:
            return {
                "subject": template.get("subject", ""),
                "html_body": parsed.get("raw_text", result),
                "text_body": parsed.get("raw_text", result),
            }
        return parsed

    @staticmethod
    def compose_email_for_lead(lead: dict, blocks: list = None,
                                template: dict = None, custom_prompt: str = "") -> dict:
        """One-click AI email composition using all lead context."""
        context_parts = [
            f"Lead: {lead.get('full_name', 'Unknown')} — {lead.get('position', '')} at {lead.get('org_name', '')}",
            f"Industry: {lead.get('org_industry', '')}",
            f"Location: {lead.get('city', '')}, {lead.get('country', '')}",
        ]

        if blocks:
            for block in blocks[:5]:
                context_parts.append(f"\n[{block.get('block_type', '')}] {block.get('title', '')}: {block.get('content', '')[:300]}")

        context = "\n".join(context_parts)

        template_guidance = ""
        if template:
            template_guidance = f"\nUse this template as a guide:\nSubject: {template.get('subject', '')}\nBody: {template.get('text_body', '')[:500]}"

        custom = f"\nAdditional instructions: {custom_prompt}" if custom_prompt else ""

        prompt = f"""Write a highly personalized outreach email using ALL the context below.
Make it feel personal, not templated. Reference specific details about their company/role.

{context}
{template_guidance}
{custom}

Return ONLY a JSON object: {{"subject": "...", "html_body": "...", "text_body": "..."}}"""

        result = AIService.chat(prompt, system_prompt=(
            "You are a world-class B2B email copywriter. "
            "Write emails that feel personal and get responses. "
            "Return ONLY valid JSON."
        ))
        parsed = AIService._parse_json_response(result)
        if "subject" not in parsed:
            return {
                "subject": "Personalized Outreach",
                "html_body": parsed.get("raw_text", result),
                "text_body": parsed.get("raw_text", result),
            }
        return parsed

    @staticmethod
    def personalize_email_for_lead(lead: dict, blocks: list,
                                    subject: str, body: str) -> dict:
        """Personalize an existing email draft for a specific lead."""
        context_parts = []
        if blocks:
            for block in blocks[:5]:
                context_parts.append(f"[{block.get('block_type', '')}] {block.get('content', '')[:300]}")

        context = "\n".join(context_parts)

        prompt = f"""Personalize this email for {lead.get('full_name', 'the recipient')} 
({lead.get('position', '')} at {lead.get('org_name', '')}).

Use these insights about them:
{context}

Original subject: {subject}
Original body: {body}

Return ONLY a JSON object: {{"subject": "...", "html_body": "...", "text_body": "..."}}"""

        result = AIService.chat(prompt, system_prompt=(
            "You are a B2B email personalization expert. "
            "Make the email feel like it was written specifically for this person. "
            "Return ONLY valid JSON."
        ))
        return AIService._parse_json_response(result)

    # ── Draft Review ──

    @staticmethod
    def review_draft(draft: dict) -> dict:
        """AI reviews a draft for quality, tone, personalization, and spam triggers."""
        prompt = f"""Review this email draft and score it:

To: {draft.get('to_name', '')} <{draft.get('to_email', '')}>
Subject: {draft.get('subject', '')}
Body: {draft.get('text_body', '') or draft.get('html_body', '')[:1000]}

Return ONLY a JSON object:
{{
  "score": 1-100,
  "notes": "Brief review notes",
  "tone": "professional/casual/aggressive/etc",
  "personalization_level": "high/medium/low/none",
  "spam_risk": "high/medium/low",
  "spam_triggers": ["list of any spam trigger words found"],
  "suggestions": ["list of 2-3 improvement suggestions"]
}}"""

        result = AIService.chat(prompt, system_prompt=(
            "You are an email deliverability and copywriting expert. "
            "Return ONLY valid JSON."
        ))
        parsed = AIService._parse_json_response(result)
        if "score" not in parsed:
            return {"score": 50, "notes": parsed.get("raw_text", "Review unavailable")}
        return parsed

    # ── Campaign Planning ──

    @staticmethod
    def suggest_campaign_plan(goal: str) -> dict:
        """AI creates a full campaign plan from a goal description."""
        prompt = f"""Create a detailed outreach campaign plan for this goal:
"{goal}"

Return ONLY a JSON object:
{{
  "campaign_name": "Suggested campaign name",
  "description": "Campaign description",
  "target_audience": "Who to target",
  "suggested_filters": {{
    "seniority": ["list"],
    "industry": ["list"],
    "companyEmployeeSize": ["list"],
    "personCountry": ["list"]
  }},
  "steps": [
    {{
      "step_number": 1,
      "type": "email",
      "delay_days": 0,
      "subject_template": "Subject line",
      "body_guidelines": "What the email should cover",
      "ai_personalize": true
    }}
  ],
  "estimated_response_rate": "X%",
  "tips": ["list of campaign tips"]
}}"""

        result = AIService.chat(prompt, system_prompt=(
            "You are a B2B outreach campaign strategist. "
            "Create data-driven campaign plans. Return ONLY valid JSON."
        ))
        return AIService._parse_json_response(result)

    @staticmethod
    def suggest_template(goal: str, audience: str = "") -> dict:
        """AI suggests which template to use or creates a new one."""
        prompt = f"""Suggest an email template for this campaign:
Goal: {goal}
Target audience: {audience}

Return ONLY a JSON object:
{{
  "template_name": "Suggested name",
  "subject": "Subject line with {{{{first_name}}}} variables",
  "html_body": "HTML email body with variables",
  "text_body": "Plain text version",
  "variables_used": ["list of variables"],
  "reasoning": "Why this template works"
}}"""

        result = AIService.chat(prompt, system_prompt=(
            "You are a B2B email template designer. "
            "Create templates that convert. Use {{variable}} syntax. "
            "Return ONLY valid JSON."
        ))
        return AIService._parse_json_response(result)

    # ── Filter Building ──

    @staticmethod
    def natural_language_to_filters(description: str) -> dict:
        """Convert natural language to Apify filter JSON."""
        prompt = f"""Convert this natural language description into Apify lead search filters.

Description: "{description}"

IMPORTANT: You MUST use ONLY the exact values listed below. Do NOT invent or paraphrase values.

Available filter fields and their EXACT allowed values:

1. seniority (list) — ONLY these exact strings:
   "Founder", "Chairman", "President", "CEO", "CXO", "Vice President",
   "Director", "Head", "Manager", "Senior", "Junior", "Entry Level", "Executive"

2. functional (list) — ONLY these exact strings:
   "Admin", "Analytics", "Applications", "Cloud", "Compliance", "Controller",
   "Customer Service", "Cyber Security", "Data Engineering", "Devops", "Digital",
   "Distribution", "Engineering", "Finance", "Fraud", "Hiring", "HR",
   "Infrastructure", "Inside Sales", "IT", "Learning", "Legal", "Marketing",
   "Network Security", "Operations", "Product Management", "Product Security",
   "Production", "Purchase", "Research", "Risk", "Sales", "Security",
   "Support", "Testing", "Training"

3. companyEmployeeSize (list) — ONLY these exact strings:
   "0 - 1", "2 - 10", "11 - 50", "51 - 200", "201 - 500",
   "501 - 1000", "1001 - 5000", "5001 - 10000", "10000+"

4. revenue (list) — ONLY these exact strings:
   "< 1M", "1M-10M", "11M-100M", "101M-500M", "501M-1B", "1B+"

5. businessModel (list) — ONLY these exact strings:
   "Product", "Services", "Solutions"

6. fundingType (list) — examples: "Pre-Seed", "Seed", "Series A", "Series B",
   "Series C", "Series D", "Series E", "Private Equity", "IPO", "Grant", "Debt"

7. personCountry (list) — full country names, e.g. "United States", "United Kingdom", "Germany"

8. personState (list) — full state/region names, e.g. "California", "New York", "Texas"

9. companyCountry (list) — same as personCountry

10. companyState (list) — same as personState

11. personTitle (list) — free-text job titles, e.g. "CEO", "CTO", "Head of Marketing"

12. industry (list) — LinkedIn industry names, e.g.:
    "Software Development", "IT Services and IT Consulting", "Financial Services",
    "Hospitals and Health Care", "Technology, Information and Internet",
    "Advertising Services", "Staffing and Recruiting", "Real Estate",
    "Manufacturing", "Retail", "Banking", "Insurance", "Education",
    "Biotechnology Research", "Pharmaceutical Manufacturing", etc.
    Use standard LinkedIn industry taxonomy names.

13. industryKeywords (list) — free-text keywords, e.g. "AI", "SaaS", "FinTech", "Blockchain"

14. companyDomain (list) — company website domains, e.g. "google.com", "stripe.com"

15. contactEmailStatus (string) — use "verified" to only get verified emails

16. fundingFromDate (string) — ISO date, e.g. "2024-01-01"

17. fundingToDate (string) — ISO date, e.g. "2026-02-28"

18. totalResults (integer) — number of results, minimum 100, maximum 30000, default 100

19. includeEmails (boolean) — true to include email addresses

Return ONLY a valid JSON object with applicable filters. Only include filters relevant to the description.
Use EXACTLY the values listed above — do not paraphrase, abbreviate, or invent new values."""

        result = AIService.chat(prompt, system_prompt=(
            "You are an expert at converting natural language into precise Apify lead search filters. "
            "You must ONLY use the exact allowed values provided in the prompt. "
            "Never invent filter values — only use values from the provided lists. "
            "Return ONLY valid JSON, no markdown, no explanation."
        ))
        parsed = AIService._parse_json_response(result)
        if "raw_text" in parsed and len(parsed) == 1:
            return {"totalResults": 100, "includeEmails": True}
        parsed.setdefault("includeEmails", True)
        parsed.setdefault("totalResults", 100)
        return parsed

    # ── Email Design Studio ──

    @staticmethod
    def generate_email_template(description: str, template_type: str = "html",
                                tone: str = "professional", style: str = "modern",
                                category: str = "cold_outreach") -> dict:
        """AI generates a full email template from a description with tone/style/category."""
        format_instruction = "MJML" if template_type == "mjml" else "HTML"

        style_guides = {
            "minimal": "Clean, lots of whitespace, simple typography, no heavy colors. Use subtle borders and light backgrounds.",
            "modern": "Contemporary design with gradient accents, rounded buttons, clean sans-serif fonts, and a polished look.",
            "bold": "Strong contrast, dark backgrounds with white text sections, large CTA buttons, impactful headings.",
            "colorful": "Vibrant colors, gradient backgrounds, colorful buttons and accents, energetic and eye-catching.",
        }
        style_guide = style_guides.get(style, style_guides["modern"])

        tone_guides = {
            "professional": "Business-appropriate, confident, clear and direct.",
            "friendly": "Warm, approachable, conversational but still business-appropriate.",
            "casual": "Relaxed, informal, like writing to a colleague.",
            "formal": "Very polished, traditional business language, respectful.",
            "urgent": "Time-sensitive, action-oriented, creates a sense of urgency.",
        }
        tone_guide = tone_guides.get(tone, tone_guides["professional"])

        body_field = "mjml_body" if template_type == "mjml" else "html_body"

        prompt = f"""Create a professional email template based on this description:
"{description}"

Category: {category.replace('_', ' ').title()}
Tone: {tone_guide}
Visual Style: {style_guide}
Format: {format_instruction}

{"For MJML: Use proper MJML tags (<mjml>, <mj-body>, <mj-section>, <mj-column>, <mj-text>, <mj-button>, <mj-image>, etc). Make it responsive and well-structured." if template_type == "mjml" else "For HTML: Use inline CSS for email compatibility. Use table-based layout for maximum email client support. Include proper DOCTYPE and meta tags."}

Use {{{{first_name}}}}, {{{{last_name}}}}, {{{{org_name}}}}, {{{{position}}}}, etc. for personalization.

Return ONLY a JSON object:
{{
  "name": "Template name",
  "subject": "Email subject with {{{{first_name}}}} variables",
  "{body_field}": "Full {format_instruction} email body with the specified style and tone",
  "text_body": "Plain text version",
  "variables_used": ["list of variables used"]
}}"""

        result = AIService.chat(prompt, system_prompt=(
            f"You are an expert email designer specializing in {format_instruction}. "
            f"Create beautiful, responsive email templates with a {style} visual style and {tone} tone. "
            "Use {{variable}} syntax for personalization. "
            "Return ONLY valid JSON."
        ))
        return AIService._parse_json_response(result)

    @staticmethod
    def generate_section_content(section_prompt: str, context: str = "") -> str:
        """AI generates content for a specific email section."""
        prompt = f"""Generate email section content based on this prompt:
"{section_prompt}"

{"Context: " + context if context else ""}

Return ONLY the content text (no JSON, no code fences). Keep it concise and professional."""

        return AIService.chat(prompt, system_prompt=(
            "You are a B2B email copywriter. Write concise, engaging content."
        ))

    # ── Send Time Optimization ──

    @staticmethod
    def suggest_send_time(lead: dict) -> dict:
        """AI suggests best send time based on lead timezone/industry."""
        prompt = f"""Suggest the best time to send an email to this person:
- Location: {lead.get('city', '')}, {lead.get('state', '')}, {lead.get('country', '')}
- Industry: {lead.get('org_industry', '')}
- Seniority: {lead.get('seniority', '')}
- Function: {lead.get('functional', '')}

Return ONLY a JSON object:
{{
  "best_day": "Tuesday",
  "best_time": "10:00 AM",
  "timezone": "EST",
  "reasoning": "Brief explanation"
}}"""

        result = AIService.chat(prompt, system_prompt=(
            "You are an email deliverability expert. "
            "Return ONLY valid JSON."
        ))
        return AIService._parse_json_response(result)

    # ── A/B Testing ──

    @staticmethod
    def generate_ab_variants(subject: str, body: str, num_variants: int = 2) -> list[dict]:
        """AI generates A/B test variants for subject and body."""
        prompt = f"""Generate {num_variants} A/B test variants for this email:

Original subject: {subject}
Original body: {body[:500]}

Return ONLY a JSON array of variants:
[
  {{
    "variant_name": "Variant A",
    "subject": "Alternative subject",
    "body_changes": "What's different in the body"
  }}
]"""

        result = AIService.chat(prompt, system_prompt=(
            "You are an email optimization expert. "
            "Create compelling A/B test variants. "
            "Return ONLY valid JSON array."
        ))
        try:
            text = result.strip()
            if text.startswith("```"):
                lines = text.split("\n")
                lines = [l for l in lines if not l.strip().startswith("```")]
                text = "\n".join(lines)
            return json.loads(text)
        except (json.JSONDecodeError, TypeError):
            return [{"variant_name": "Variant A", "subject": subject, "body_changes": "No changes"}]

    # ── Dashboard Suggestions ──

    @staticmethod
    def get_smart_suggestions(stats: dict) -> list[dict]:
        """AI analyzes pipeline and suggests next best actions."""
        prompt = f"""Based on these outreach pipeline stats, suggest 3-5 actionable next steps:

Stats:
- Total leads: {stats.get('total_leads', 0)}
- Active campaigns: {stats.get('active_campaigns', 0)}
- Pending drafts: {stats.get('pending_drafts', 0)}
- Approved queue: {stats.get('approved_queue', 0)}
- Sent today: {stats.get('sent_today', 0)}
- Total sent: {stats.get('total_sent', 0)}

Return ONLY a JSON array:
[
  {{
    "priority": "high/medium/low",
    "message": "What to do",
    "action": "Button label",
    "link": "/url-path"
  }}
]"""

        result = AIService.chat(prompt, system_prompt=(
            "You are a B2B outreach strategist. "
            "Return ONLY valid JSON array."
        ))
        try:
            text = result.strip()
            if text.startswith("```"):
                lines = text.split("\n")
                lines = [l for l in lines if not l.strip().startswith("```")]
                text = "\n".join(lines)
            return json.loads(text)
        except (json.JSONDecodeError, TypeError):
            return []

    # ── Natural Language Search ──

    @staticmethod
    def natural_language_search(query: str, entities: dict) -> list[dict]:
        """AI-powered natural language search across all entities."""
        # Build a compact summary of available data
        summary_parts = []
        for entity_type, items in entities.items():
            if items:
                summary_parts.append(f"\n{entity_type} ({len(items)} total):")
                for item in items[:10]:
                    if entity_type == "leads":
                        summary_parts.append(f"  - {item.get('full_name', '')} ({item.get('org_name', '')}) [id:{item.get('id', '')}]")
                    elif entity_type == "campaigns":
                        summary_parts.append(f"  - {item.get('name', '')} [{item.get('status', '')}] [id:{item.get('id', '')}]")
                    elif entity_type == "templates":
                        summary_parts.append(f"  - {item.get('name', '')} [id:{item.get('id', '')}]")

        summary = "\n".join(summary_parts)

        prompt = f"""Search query: "{query}"

Available data:
{summary}

Return ONLY a JSON array of matching results:
[
  {{
    "type": "lead/campaign/template",
    "id": "entity id",
    "title": "display title",
    "subtitle": "additional info",
    "relevance": "why this matches"
  }}
]"""

        result = AIService.chat(prompt, system_prompt=(
            "You are a search assistant. Find the most relevant results. "
            "Return ONLY valid JSON array."
        ))
        try:
            text = result.strip()
            if text.startswith("```"):
                lines = text.split("\n")
                lines = [l for l in lines if not l.strip().startswith("```")]
                text = "\n".join(lines)
            return json.loads(text)
        except (json.JSONDecodeError, TypeError):
            return []

    # ── Context-Aware Chat ──

    @staticmethod
    def context_aware_chat(prompt: str, context: dict = None,
                           system_prompt: str = None) -> str:
        """
        AI chat with full application context injected.
        context can include: lead, campaign, template, blocks, business, stats.
        """
        context_parts = []

        if context:
            if context.get("business"):
                biz = context["business"]
                context_parts.append(
                    f"Current Business: {biz.get('name', 'N/A')} "
                    f"({biz.get('industry', 'N/A')}, {biz.get('website', 'N/A')})"
                )

            if context.get("lead"):
                lead = context["lead"]
                context_parts.append(
                    f"\nLead Context:\n"
                    f"  Name: {lead.get('full_name', 'N/A')}\n"
                    f"  Title: {lead.get('position', 'N/A')}\n"
                    f"  Company: {lead.get('org_name', 'N/A')}\n"
                    f"  Industry: {lead.get('org_industry', 'N/A')}\n"
                    f"  Email: {lead.get('email', 'N/A')}\n"
                    f"  Score: {lead.get('score', 'N/A')}\n"
                    f"  Status: {lead.get('status', 'N/A')}"
                )

            if context.get("blocks"):
                context_parts.append("\nLead Enrichment Data:")
                for block in context["blocks"][:5]:
                    context_parts.append(
                        f"  [{block.get('block_type', '')}] "
                        f"{block.get('title', '')}: "
                        f"{block.get('content', '')[:300]}"
                    )

            if context.get("campaign"):
                camp = context["campaign"]
                context_parts.append(
                    f"\nCampaign Context:\n"
                    f"  Name: {camp.get('name', 'N/A')}\n"
                    f"  Status: {camp.get('status', 'N/A')}\n"
                    f"  Description: {camp.get('description', 'N/A')}"
                )

            if context.get("template"):
                tmpl = context["template"]
                context_parts.append(
                    f"\nTemplate Context:\n"
                    f"  Name: {tmpl.get('name', 'N/A')}\n"
                    f"  Subject: {tmpl.get('subject', 'N/A')}"
                )

            if context.get("stats"):
                stats = context["stats"]
                context_parts.append(
                    f"\nPipeline Stats:\n"
                    f"  Total Leads: {stats.get('total_leads', 0)}\n"
                    f"  Active Campaigns: {stats.get('active_campaigns', 0)}\n"
                    f"  Pending Drafts: {stats.get('pending_drafts', 0)}\n"
                    f"  Total Sent: {stats.get('total_sent', 0)}"
                )

        context_text = "\n".join(context_parts) if context_parts else ""

        full_prompt = prompt
        if context_text:
            full_prompt = (
                f"Context (use this to inform your response):\n"
                f"{context_text}\n\n"
                f"User's question/request:\n{prompt}"
            )

        default_system = (
            "You are an expert B2B sales outreach assistant integrated into the "
            "AI Based Email Marketing platform. You have access to the user's lead data, "
            "campaigns, templates, and enrichment information. Provide actionable, "
            "specific advice based on the context provided. Be concise and practical."
        )

        return AIService.chat(
            full_prompt,
            system_prompt=system_prompt or default_system
        )
