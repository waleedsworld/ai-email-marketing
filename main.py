"""
Apify Lead Scraper API Wrapper & Flask Server
==============================================
A complete wrapper around the Apify "Leads Scraper PPE" actor
(peakydev/leads-scraper-ppe), exposed as a local Flask REST API.
Fetch leads, apply filters, and export results to CSV via curl.
"""

import os
import csv
import io
import sys
import time
import logging
from typing import Optional

import requests
from dotenv import load_dotenv
from flask import Flask, request, jsonify, Response

logging.basicConfig(level=logging.INFO, stream=sys.stderr)

# ──────────────────────────────────────────────
# Load environment variables
# ──────────────────────────────────────────────
load_dotenv()

APIFY_API_KEY = os.getenv("APIFY_API_KEY")
if not APIFY_API_KEY:
    raise RuntimeError("APIFY_API_KEY is not set. Add it to .env or export it.")

# Actor: peakydev/leads-scraper-ppe  (ID: T1XDXWc1L92AfIJtd)
ACTOR_ID = "peakydev~leads-scraper-ppe"
APIFY_BASE_URL = os.getenv("APIFY_BASE_URL", "https://api.apify.com/v2")


# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
#  Apify Wrapper Class
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
class ApifyLeadFinder:
    """Complete wrapper around the Apify Leads Scraper PPE actor."""

    # All supported input fields with their types for validation
    SUPPORTED_FIELDS = {
        "totalResults":        {"type": int,  "min": 100, "max": 30000, "default": 10000},
        "firstName":           {"type": str},
        "lastName":            {"type": str},
        "personTitle":         {"type": list, "max_items": 100},
        "seniority":           {"type": list},
        "functional":          {"type": list},
        "companyEmployeeSize": {"type": list},
        "personCountry":       {"type": list},
        "personState":         {"type": list},
        "industry":            {"type": list},
        "industryKeywords":    {"type": list, "max_items": 100},
        "revenue":             {"type": list},
        "fundingType":         {"type": list},
        "fundingFromDate":     {"type": str},
        "fundingToDate":       {"type": str},
        "businessModel":       {"type": list},
        "companyCountry":      {"type": list},
        "companyState":        {"type": list},
        "companyDomain":       {"type": list, "max_items": 10},
        "contactEmailStatus":  {"type": str,  "options": ["verified"]},
        "includeEmails":       {"type": bool},
    }

    VALID_SENIORITY = [
        "Founder", "Chairman", "President", "CEO",
        "CXO", "Vice President", "Director", "Head",
        "Manager", "Senior", "Junior", "Entry Level", "Executive",
    ]

    VALID_FUNCTIONAL = [
        "Admin", "Analytics", "Applications", "Cloud",
        "Compliance", "Controller", "Customer Service", "Cyber Security",
        "Data Engineering", "Devops", "Digital", "Distribution",
        "Engineering", "Finance", "Fraud", "Hiring",
        "HR", "Infrastructure", "Inside Sales", "IT",
        "Learning", "Legal", "Marketing", "Network Security",
        "Operations", "Product Management", "Product Security",
        "Production", "Purchase", "Research", "Risk",
        "Sales", "Security", "Support", "Testing", "Training",
    ]

    VALID_EMPLOYEE_SIZE = [
        "0 - 1", "2 - 10", "11 - 50", "51 - 200",
        "201 - 500", "501 - 1000", "1001 - 5000",
        "5001 - 10000", "10000+",
    ]

    VALID_REVENUE = [
        "< 1M", "1M-10M", "11M-100M", "101M-500M",
        "501M-1B", "1B+",
    ]

    VALID_BUSINESS_MODEL = ["Product", "Services", "Solutions"]

    def __init__(self, api_key: str):
        self.api_key = api_key
        self.base_url = APIFY_BASE_URL
        self.actor_id = ACTOR_ID
        self.session = requests.Session()
        self.session.headers.update({
            "Content-Type": "application/json",
        })

    # ── Auth helper ───────────────────────────
    def _auth_params(self, extra: dict | None = None) -> dict:
        """Return query params with the API token included."""
        params = {"token": self.api_key}
        if extra:
            params.update(extra)
        return params

    # ── Validation helpers ────────────────────
    def _validate_input(self, params: dict) -> dict:
        """Validate and sanitize input parameters."""
        clean = {}
        for key, value in params.items():
            if key not in self.SUPPORTED_FIELDS:
                raise ValueError(f"Unknown parameter: '{key}'")

            spec = self.SUPPORTED_FIELDS[key]

            # Type check
            if not isinstance(value, spec["type"]):
                raise TypeError(
                    f"'{key}' must be {spec['type'].__name__}, "
                    f"got {type(value).__name__}"
                )

            # Range check for integers
            if spec["type"] is int:
                lo = spec.get("min")
                hi = spec.get("max")
                if lo is not None and value < lo:
                    raise ValueError(f"'{key}' minimum is {lo}, got {value}")
                if hi is not None and value > hi:
                    raise ValueError(f"'{key}' maximum is {hi}, got {value}")

            # Max items check for lists
            if spec["type"] is list:
                max_items = spec.get("max_items")
                if max_items and len(value) > max_items:
                    raise ValueError(
                        f"'{key}' allows max {max_items} items, got {len(value)}"
                    )

            # Options check for strings
            if spec["type"] is str and "options" in spec:
                if value not in spec["options"]:
                    raise ValueError(
                        f"'{key}' must be one of {spec['options']}, got '{value}'"
                    )

            clean[key] = value

        return clean

    @staticmethod
    def _clean_leads(raw_items: list) -> list:
        """
        Remove the actor's status/info rows (e.g. the first row that only
        has 'fullName' with an emoji message) and return real lead records.
        Also detect quota/limit messages and raise an error.
        """
        cleaned = []
        for item in raw_items:
            # Detect quota / rate-limit messages from the actor
            full_name = item.get("fullName", "")
            if "exceeded" in full_name.lower() or "limit" in full_name.lower():
                raise RuntimeError(f"Apify actor message: {full_name}")

            # Real leads have a 'personId' or at least 'firstName'/'lastName'
            if item.get("personId") or item.get("firstName") or item.get("email"):
                cleaned.append(item)
        return cleaned

    # ── Core API methods ──────────────────────
    def run_actor_sync(self, input_data: dict, timeout_secs: int = 300,
                       max_retries: int = 3) -> list:
        """
        Run the actor synchronously and return dataset items directly.
        Uses the run-sync-get-dataset-items endpoint.
        Retries up to *max_retries* times on transient 5xx / connection errors.
        """
        validated = self._validate_input(input_data)

        url = (
            f"{self.base_url}/acts/{self.actor_id}"
            f"/run-sync-get-dataset-items"
        )
        params = self._auth_params({"timeout": timeout_secs})

        log = logging.getLogger("apify")
        last_exc = None
        # Statuses worth retrying (includes 0 = no response received)
        RETRYABLE = {0, 408, 429, 500, 502, 503, 504}

        for attempt in range(1, max_retries + 1):
            try:
                log.info(f"attempt {attempt}/{max_retries} — calling Apify sync endpoint…")
                resp = self.session.post(url, json=validated, params=params,
                                         timeout=timeout_secs)
                resp.raise_for_status()
                raw = resp.json()
                leads = self._clean_leads(raw)
                log.info(f"attempt {attempt} SUCCESS — {len(leads)} leads returned")
                return leads
            except (requests.ConnectionError, requests.Timeout) as e:
                last_exc = e
                log.warning(f"attempt {attempt} connection/timeout: {type(e).__name__}: {e}")
            except requests.HTTPError as e:
                # NOTE: Response.__bool__() is False for error codes,
                # so we must use `is not None` instead of truthiness.
                status = e.response.status_code if e.response is not None else 0
                body = ""
                try:
                    body = e.response.text[:2000] if e.response is not None else ""
                except Exception:
                    pass
                log.warning(f"attempt {attempt} HTTP {status} — {type(e).__name__}: {e} — body: {body}")
                if status in RETRYABLE and attempt < max_retries:
                    last_exc = e
                else:
                    raise
            except Exception as e:
                # Catch-all for unexpected errors (SSL, JSON decode, etc.)
                last_exc = e
                log.warning(f"attempt {attempt} unexpected {type(e).__name__}: {e}")
                if attempt >= max_retries:
                    raise

            if attempt < max_retries:
                wait = 5 * attempt          # 5s, 10s back-off
                log.info(f"waiting {wait}s before retry…")
                time.sleep(wait)

        # All retries exhausted
        raise last_exc  # type: ignore[misc]

    def run_actor_async(self, input_data: dict) -> dict:
        """
        Start an actor run asynchronously.  Returns run metadata
        (including runId) so you can poll for results later.
        """
        validated = self._validate_input(input_data)

        url = f"{self.base_url}/acts/{self.actor_id}/runs"
        resp = self.session.post(url, json=validated, params=self._auth_params())
        resp.raise_for_status()
        return resp.json()

    def get_run_status(self, run_id: str) -> dict:
        """Check the status of an actor run."""
        url = f"{self.base_url}/actor-runs/{run_id}"
        resp = self.session.get(url, params=self._auth_params())
        resp.raise_for_status()
        return resp.json()

    def wait_for_run(self, run_id: str, poll_interval: int = 5,
                     timeout: int = 600) -> dict:
        """Poll until the run finishes or times out."""
        start = time.time()
        while time.time() - start < timeout:
            data = self.get_run_status(run_id)
            status = data.get("data", {}).get("status")
            if status in ("SUCCEEDED", "FAILED", "ABORTED", "TIMED-OUT"):
                return data
            time.sleep(poll_interval)
        raise TimeoutError(f"Run {run_id} did not finish within {timeout}s")

    def get_dataset_items(self, dataset_id: str,
                          limit: Optional[int] = None,
                          offset: int = 0,
                          fmt: str = "json") -> list | str:
        """
        Fetch items from a dataset.
        fmt can be 'json', 'csv', 'xlsx', 'rss'.
        """
        url = f"{self.base_url}/datasets/{dataset_id}/items"
        extra = {"format": fmt, "offset": offset}
        if limit is not None:
            extra["limit"] = limit

        resp = self.session.get(url, params=self._auth_params(extra))
        resp.raise_for_status()

        if fmt == "json":
            return self._clean_leads(resp.json())
        return resp.text

    def get_run_dataset_items(self, run_id: str,
                              limit: Optional[int] = None,
                              offset: int = 0) -> list:
        """Convenience: get dataset items from a run's default dataset."""
        run_data = self.get_run_status(run_id)
        dataset_id = run_data["data"]["defaultDatasetId"]
        return self.get_dataset_items(dataset_id, limit=limit, offset=offset)

    # ── High-level convenience ────────────────
    def fetch_leads(self, filters: dict, total: int = 100) -> list:
        """
        One-call method: set filters, run the actor synchronously,
        and return the list of lead dicts.
        """
        filters["totalResults"] = max(100, min(total, 30000))
        filters.setdefault("includeEmails", True)
        return self.run_actor_sync(filters)

    # ── CSV helpers ───────────────────────────
    # Preferred column order for the CSV output
    CSV_COLUMN_ORDER = [
        "personId", "firstName", "lastName", "fullName",
        "position", "seniority", "functional",
        "email", "linkedinUrl",
        "city", "state", "country",
        "organizationName", "organizationWebsite",
        "organizationLinkedinUrl", "organizationFoundedYear",
        "organizationIndustry", "organizationSize",
        "organizationCity", "organizationState", "organizationCountry",
        "organizationDescription", "organizationSpecialities",
    ]

    @classmethod
    def leads_to_csv(cls, leads: list) -> str:
        """Convert a list of lead dicts to a CSV string."""
        if not leads:
            return ""

        # Collect all unique keys across every record, ordered nicely
        seen = set()
        fieldnames = []
        # First add known columns in preferred order
        for col in cls.CSV_COLUMN_ORDER:
            for lead in leads:
                if col in lead and col not in seen:
                    fieldnames.append(col)
                    seen.add(col)
                    break
        # Then add any remaining columns
        for lead in leads:
            for k in lead.keys():
                if k not in seen:
                    fieldnames.append(k)
                    seen.add(k)

        buf = io.StringIO()
        writer = csv.DictWriter(buf, fieldnames=fieldnames,
                                extrasaction="ignore")
        writer.writeheader()
        writer.writerows(leads)
        return buf.getvalue()

    @staticmethod
    def save_csv(leads: list, filepath: str) -> str:
        """Save leads to a CSV file and return the absolute path."""
        csv_text = ApifyLeadFinder.leads_to_csv(leads)
        abs_path = os.path.abspath(filepath)
        with open(abs_path, "w", newline="", encoding="utf-8") as f:
            f.write(csv_text)
        return abs_path


# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
#  Flask REST API
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
app = Flask(__name__)
finder = ApifyLeadFinder(APIFY_API_KEY)


@app.route("/", methods=["GET"])
def index():
    """Health check / usage info."""
    return jsonify({
        "status": "ok",
        "actor": "peakydev/leads-scraper-ppe",
        "endpoints": {
            "POST /leads":           "Fetch leads (JSON body with filters)",
            "POST /leads/csv":       "Fetch leads and return CSV download",
            "POST /leads/save-csv":  "Fetch leads and save CSV to disk",
            "POST /leads/async":     "Start an async actor run",
            "GET  /run/<run_id>":    "Check status of an async run",
            "GET  /run/<run_id>/results": "Get results of a finished run",
        },
        "example_curl": (
            'curl -X POST http://localhost:5050/leads '
            '-H "Content-Type: application/json" '
            '-d \'{"totalResults":100,"personCountry":["United States"],'
            '"seniority":["CEO"],"includeEmails":true}\''
        ),
    })


@app.route("/leads", methods=["POST"])
def fetch_leads():
    """
    Fetch leads synchronously.  Returns JSON array of leads.
    Accepts all supported filter fields in the JSON body.
    """
    log = logging.getLogger("apify.route")
    body = request.get_json(force=True)
    if not body:
        return jsonify({"error": "Request body is required"}), 400

    log.info(f"POST /leads — filters: {body}")

    try:
        leads = finder.fetch_leads(body)
        log.info(f"POST /leads — returning {len(leads)} leads")
        return jsonify({
            "count": len(leads),
            "leads": leads,
        })
    except (ValueError, TypeError) as e:
        log.error(f"Validation error: {e}")
        return jsonify({"error": str(e)}), 422
    except RuntimeError as e:
        log.error(f"Runtime error (quota?): {e}")
        return jsonify({"error": str(e)}), 429
    except requests.HTTPError as e:
        status = e.response.status_code if e.response is not None else "?"
        resp_body = ""
        try:
            resp_body = e.response.text[:2000] if e.response is not None else ""
        except Exception:
            pass
        log.error(f"Apify HTTP {status} — {type(e).__name__}: {e} — body: {resp_body}")
        return jsonify({
            "error": f"Apify API error (HTTP {status}): {resp_body or str(e)}",
        }), status if isinstance(status, int) and status >= 400 else 502
    except Exception as e:
        log.error(f"Unexpected error: {type(e).__name__}: {e}")
        return jsonify({
            "error": f"Unexpected error: {type(e).__name__}: {e}",
        }), 500


@app.route("/leads/csv", methods=["POST"])
def fetch_leads_csv():
    """
    Fetch leads and return them as a downloadable CSV.
    """
    body = request.get_json(force=True)
    if not body:
        return jsonify({"error": "Request body is required"}), 400

    try:
        leads = finder.fetch_leads(body)
        csv_text = ApifyLeadFinder.leads_to_csv(leads)
        return Response(
            csv_text,
            mimetype="text/csv",
            headers={"Content-Disposition": "attachment; filename=leads.csv"},
        )
    except (ValueError, TypeError) as e:
        return jsonify({"error": str(e)}), 422
    except RuntimeError as e:
        return jsonify({"error": str(e)}), 429
    except requests.HTTPError as e:
        return jsonify({
            "error": "Apify API error",
            "details": str(e),
        }), 502


@app.route("/leads/save-csv", methods=["POST"])
def fetch_leads_save_csv():
    """
    Fetch leads and save them to a CSV file on disk.
    Optional query param: ?path=output.csv  (default: leads_output.csv)
    """
    body = request.get_json(force=True)
    if not body:
        return jsonify({"error": "Request body is required"}), 400

    filepath = request.args.get("path", "leads_output.csv")

    try:
        leads = finder.fetch_leads(body)
        saved_path = ApifyLeadFinder.save_csv(leads, filepath)
        return jsonify({
            "count": len(leads),
            "saved_to": saved_path,
            "leads": leads,
        })
    except (ValueError, TypeError) as e:
        return jsonify({"error": str(e)}), 422
    except RuntimeError as e:
        return jsonify({"error": str(e)}), 429
    except requests.HTTPError as e:
        return jsonify({
            "error": "Apify API error",
            "details": str(e),
        }), 502


@app.route("/leads/async", methods=["POST"])
def start_async_run():
    """Start an async actor run. Returns run metadata with runId."""
    body = request.get_json(force=True)
    if not body:
        return jsonify({"error": "Request body is required"}), 400

    try:
        result = finder.run_actor_async(body)
        run_id = result.get("data", {}).get("id")
        return jsonify({
            "message": "Actor run started",
            "runId": run_id,
            "full_response": result,
        })
    except (ValueError, TypeError) as e:
        return jsonify({"error": str(e)}), 422
    except RuntimeError as e:
        return jsonify({"error": str(e)}), 429
    except requests.HTTPError as e:
        return jsonify({
            "error": "Apify API error",
            "details": str(e),
        }), 502


@app.route("/run/<run_id>", methods=["GET"])
def check_run(run_id):
    """Check the status of an async run."""
    try:
        result = finder.get_run_status(run_id)
        return jsonify(result)
    except requests.HTTPError as e:
        return jsonify({"error": str(e)}), 502


@app.route("/run/<run_id>/results", methods=["GET"])
def get_run_results(run_id):
    """Get results from a finished run. Optional ?limit=N&offset=M."""
    limit = request.args.get("limit", type=int)
    offset = request.args.get("offset", default=0, type=int)

    try:
        items = finder.get_run_dataset_items(run_id, limit=limit, offset=offset)
        return jsonify({"count": len(items), "leads": items})
    except requests.HTTPError as e:
        return jsonify({"error": str(e)}), 502


# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
#  Entry point
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
if __name__ == "__main__":
    print("=" * 60)
    print("  Apify Lead Scraper API Server")
    print("  Actor: peakydev/leads-scraper-ppe")
    print("  Running on http://localhost:5050")
    print("=" * 60)
    print()
    print("Quick-start curl commands:")
    print()
    print("1) Fetch leads (JSON):")
    print('''   curl -s -X POST http://localhost:5050/leads \\
     -H "Content-Type: application/json" \\
     -d '{
       "totalResults": 100,
       "firstName": "John",
       "personCountry": ["United States"],
       "personState": ["California"],
       "seniority": ["CEO", "Founder"],
       "companyEmployeeSize": ["11 - 50", "51 - 200"],
       "industry": ["Public Safety"],
       "industryKeywords": ["AI"],
       "contactEmailStatus": "verified",
       "includeEmails": true
     }' | python3 -m json.tool''')
    print()
    print("2) Fetch leads & save to CSV:")
    print('''   curl -s -X POST "http://localhost:5050/leads/save-csv?path=leads_output.csv" \\
     -H "Content-Type: application/json" \\
     -d '{
       "totalResults": 100,
       "personCountry": ["United States"],
       "seniority": ["CEO"],
       "includeEmails": true
     }' | python3 -m json.tool''')
    print()
    print("3) Download CSV directly:")
    print('''   curl -s -X POST http://localhost:5050/leads/csv \\
     -H "Content-Type: application/json" \\
     -d '{
       "totalResults": 100,
       "personCountry": ["United States"],
       "seniority": ["CEO"],
       "includeEmails": true
     }' -o leads.csv''')
    print()
    print("=" * 60)

    app.run(host="0.0.0.0", port=5050, debug=True)
