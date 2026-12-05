"""
Email Service — Send emails via Brevo API, track attempts.
"""

import json
import os
import time

import requests
from dotenv import load_dotenv

from services.schemas import drafts_store, sent_emails_store, campaigns_store
from services.event_service import EventService

load_dotenv()

BREVO_API_KEY = os.getenv("BREVO_API_KEY", "")
BREVO_URL = os.getenv("BREVO_API_BASE", "https://api.brevo.com/v3").rstrip("/") + "/smtp/email"


class EmailService:
    """Send emails via Brevo and track every attempt."""

    @staticmethod
    def _get_settings() -> dict:
        """Load settings from settings.json."""
        settings_path = os.path.join(
            os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
            "data", "settings.json"
        )
        try:
            with open(settings_path, "r") as f:
                return json.load(f)
        except (FileNotFoundError, json.JSONDecodeError):
            return {}

    @staticmethod
    def send_email(to_email: str, to_name: str, subject: str,
                   html_body: str, sender_name: str = "TechRealm",
                   sender_email: str = "noreply@techrealm.online") -> dict:
        """
        Send a single email via Brevo.
        Returns full result dict with payloads.
        """
        settings = EmailService._get_settings()
        mock_mode = settings.get("mock_email", False)

        request_payload = {
            "sender": {"name": sender_name, "email": sender_email},
            "to": [{"email": to_email, "name": to_name}],
            "subject": subject,
            "htmlContent": html_body,
        }

        if mock_mode:
            return {
                "success": True,
                "message_id": f"mock-{int(time.time())}",
                "request_payload": request_payload,
                "response_payload": {"messageId": f"mock-{int(time.time())}"},
                "http_status": 200,
                "error": None,
            }

        headers = {
            "accept": "application/json",
            "api-key": BREVO_API_KEY,
            "content-type": "application/json",
        }

        try:
            resp = requests.post(BREVO_URL, headers=headers,
                                 json=request_payload, timeout=30)
            response_data = resp.json() if resp.content else {}

            if resp.status_code in (200, 201):
                return {
                    "success": True,
                    "message_id": response_data.get("messageId", ""),
                    "request_payload": request_payload,
                    "response_payload": response_data,
                    "http_status": resp.status_code,
                    "error": None,
                }
            else:
                return {
                    "success": False,
                    "message_id": "",
                    "request_payload": request_payload,
                    "response_payload": response_data,
                    "http_status": resp.status_code,
                    "error": response_data.get("message", str(resp.status_code)),
                }
        except Exception as e:
            EventService.log_error("brevo", "send_failed", str(e))
            return {
                "success": False,
                "message_id": "",
                "request_payload": request_payload,
                "response_payload": {},
                "http_status": 0,
                "error": str(e),
            }

    @staticmethod
    def send_draft(draft_id: str) -> dict:
        """Send a draft email. Updates draft status and logs to sent_emails."""
        draft = drafts_store.read_one(draft_id)
        if not draft:
            return {"success": False, "error": "Draft not found"}

        if draft.get("status") not in ("approved", "pending"):
            return {"success": False, "error": f"Draft status is '{draft.get('status')}', expected 'approved'"}

        result = EmailService.send_email(
            to_email=draft.get("to_email", ""),
            to_name=draft.get("to_name", ""),
            subject=draft.get("subject", ""),
            html_body=draft.get("html_body", ""),
            sender_name=draft.get("sender_name", "TechRealm"),
            sender_email=draft.get("sender_email", "noreply@techrealm.online"),
        )

        # Record in sent_emails
        sent_record = {
            "draft_id": draft_id,
            "lead_id": draft.get("lead_id", ""),
            "campaign_id": draft.get("campaign_id", ""),
            "sender_email": draft.get("sender_email", ""),
            "to_email": draft.get("to_email", ""),
            "to_name": draft.get("to_name", ""),
            "subject": draft.get("subject", ""),
            "html_body": draft.get("html_body", ""),
            "status": "sent" if result["success"] else "failed",
            "brevo_message_id": result.get("message_id", ""),
            "brevo_request_payload": json.dumps(result.get("request_payload", {})),
            "brevo_response_payload": json.dumps(result.get("response_payload", {})),
            "brevo_http_status": str(result.get("http_status", "")),
            "error_message": result.get("error", "") or "",
            "attempt_number": "1",
            "sent_at": "" if not result["success"] else sent_emails_store._now(),
        }
        sent_emails_store.append(sent_record)

        # Update draft status
        new_status = "sent" if result["success"] else "failed"
        drafts_store.update(draft_id, {"status": new_status})

        # Update campaign stats
        if draft.get("campaign_id"):
            campaign = campaigns_store.read_one(draft["campaign_id"])
            if campaign:
                if result["success"]:
                    campaigns_store.update(draft["campaign_id"], {
                        "sent_count": str(int(campaign.get("sent_count", "0")) + 1)
                    })
                else:
                    campaigns_store.update(draft["campaign_id"], {
                        "failed_count": str(int(campaign.get("failed_count", "0")) + 1)
                    })

        # Log event
        event_type = "email.sent" if result["success"] else "email.failed"
        EventService.log("sent_email", sent_record.get("id", ""), event_type, {
            "to": draft.get("to_email"),
            "message_id": result.get("message_id"),
            "error": result.get("error"),
        })

        return result

    @staticmethod
    def send_batch(draft_ids: list[str], delay_seconds: int = 2) -> list[dict]:
        """Send multiple drafts with throttle."""
        results = []
        for i, draft_id in enumerate(draft_ids):
            result = EmailService.send_draft(draft_id)
            results.append({"draft_id": draft_id, **result})
            if i < len(draft_ids) - 1 and delay_seconds > 0:
                time.sleep(delay_seconds)
        return results

    @staticmethod
    def retry_send(sent_id: str) -> dict:
        """Retry a failed send."""
        sent = sent_emails_store.read_one(sent_id)
        if not sent:
            return {"success": False, "error": "Sent record not found"}

        result = EmailService.send_email(
            to_email=sent.get("to_email", ""),
            to_name=sent.get("to_name", ""),
            subject=sent.get("subject", ""),
            html_body=sent.get("html_body", ""),
            sender_email=sent.get("sender_email", "noreply@techrealm.online"),
        )

        attempt = int(sent.get("attempt_number", "1")) + 1
        sent_emails_store.update(sent_id, {
            "status": "sent" if result["success"] else "failed",
            "brevo_message_id": result.get("message_id", ""),
            "brevo_response_payload": json.dumps(result.get("response_payload", {})),
            "brevo_http_status": str(result.get("http_status", "")),
            "error_message": result.get("error", "") or "",
            "attempt_number": str(attempt),
            "sent_at": sent_emails_store._now() if result["success"] else "",
        })

        EventService.log("sent_email", sent_id, "email.retried", {
            "attempt": attempt, "success": result["success"]
        })

        return result

    @staticmethod
    def get_sent_emails(filters=None, page=1, per_page=50) -> dict:
        return sent_emails_store.read_filtered(filters=filters, page=page, per_page=per_page)

    @staticmethod
    def get_sent_email(sent_id: str) -> dict | None:
        return sent_emails_store.read_one(sent_id)

    @staticmethod
    def get_queue(page=1, per_page=50) -> dict:
        """Get approved drafts ready to send."""
        return drafts_store.read_filtered(
            filters={"status": "approved"},
            page=page, per_page=per_page,
        )

