"""
Apify LinkedIn Profile Scraper API Wrapper & Flask Server
==========================================================
A complete wrapper around the Apify "LinkedIn Profile Scraper" actor,
exposed as a local Flask REST API.  Scrape public LinkedIn profiles
without login — get experience, education, skills, articles, and more.
"""

import os
import csv
import io
import json
import time
from typing import Optional

import requests
from dotenv import load_dotenv
from flask import Flask, request, jsonify, Response

# ──────────────────────────────────────────────
# Load environment variables
# ──────────────────────────────────────────────
load_dotenv()

APIFY_API_KEY = os.getenv("APIFY_API_KEY")
if not APIFY_API_KEY:
    raise RuntimeError("APIFY_API_KEY is not set. Add it to .env or export it.")

# Actor ID for "LinkedIn Profile Scraper"
ACTOR_ID = "crawlkit~best-linkedin-profile-scraper"
APIFY_BASE_URL = "https://api.apify.com/v2"


# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
#  Apify Wrapper Class
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
class LinkedInProfileScraper:
    """Complete wrapper around the Apify LinkedIn Profile Scraper actor."""

    # All supported input fields with their types and constraints
    SUPPORTED_FIELDS = {
        "url": {
            "type": str,
            "required": True,
            "description": "Full LinkedIn profile URL (e.g., https://www.linkedin.com/in/username)",
        },
        "use_cache": {
            "type": bool,
            "required": False,
            "default": True,
            "description": "Use cached data if available to reduce costs and speed up requests",
        },
        "maximum_cache_age": {
            "type": int,
            "required": False,
            "default": 2592000,
            "min": 0,
            "description": "Maximum age of cached data in seconds (default: 2592000 = 30 days)",
        },
    }

    def __init__(self, api_key: str):
        self.api_key = api_key
        self.base_url = APIFY_BASE_URL
        self.actor_id = ACTOR_ID
        self.session = requests.Session()
        self.session.headers.update({
            "Authorization": f"Bearer {self.api_key}",
            "Content-Type": "application/json",
        })

    # ── Validation helpers ────────────────────
    def _validate_input(self, params: dict) -> dict:
        """Validate and sanitize input parameters."""
        clean = {}

        # Check for unknown fields
        for key in params:
            if key not in self.SUPPORTED_FIELDS:
                raise ValueError(f"Unknown parameter: '{key}'")

        # Check required fields
        for key, spec in self.SUPPORTED_FIELDS.items():
            if spec.get("required") and key not in params:
                raise ValueError(f"Missing required parameter: '{key}'")

        for key, value in params.items():
            spec = self.SUPPORTED_FIELDS[key]

            # Type check
            if not isinstance(value, spec["type"]):
                raise TypeError(
                    f"'{key}' must be {spec['type'].__name__}, got {type(value).__name__}"
                )

            # URL validation
            if key == "url":
                if not value.startswith("https://www.linkedin.com/in/"):
                    raise ValueError(
                        f"'url' must be a valid LinkedIn profile URL "
                        f"(e.g., https://www.linkedin.com/in/username), got '{value}'"
                    )

            # Range check for integers
            if spec["type"] is int:
                lo = spec.get("min")
                if lo is not None and value < lo:
                    raise ValueError(f"'{key}' minimum is {lo}, got {value}")

            clean[key] = value

        # Apply defaults for missing optional fields
        for key, spec in self.SUPPORTED_FIELDS.items():
            if key not in clean and "default" in spec:
                clean[key] = spec["default"]

        return clean

    # ── Core API methods ──────────────────────
    def run_actor_sync(self, input_data: dict, timeout_secs: int = 300) -> dict:
        """
        Run the actor synchronously and return the extracted profile data.
        Starts a run with waitForFinish, then fetches dataset items.
        """
        validated = self._validate_input(input_data)

        # Start run and wait for it to finish
        url = f"{self.base_url}/acts/{self.actor_id}/runs"
        params = {"waitForFinish": timeout_secs}

        resp = self.session.post(url, json=validated, params=params)
        resp.raise_for_status()
        run_data = resp.json()

        run_status = run_data.get("data", {}).get("status")
        if run_status != "SUCCEEDED":
            raise RuntimeError(
                f"Actor run did not succeed. Status: {run_status}, "
                f"Message: {run_data.get('data', {}).get('statusMessage', 'N/A')}"
            )

        # Fetch dataset items
        dataset_id = run_data["data"]["defaultDatasetId"]
        items = self.get_dataset_items(dataset_id)

        if not items:
            return {"success": False, "error": "No data returned from actor"}

        # Extract the profile from the nested response structure
        return self._extract_profile(items[0])

    @staticmethod
    def _extract_profile(raw_item: dict) -> dict:
        """
        Extract and normalize profile data from the actor's nested response
        into a clean flat structure matching the expected output format.
        """
        if not raw_item.get("success"):
            return {"success": False, "error": "Actor returned unsuccessful result"}

        data = raw_item.get("data", {})
        persons = data.get("persons", [])
        if not persons:
            return {"success": False, "error": "No person data found"}

        person_info = persons[0].get("person", {})

        # Build the normalized profile
        profile = {
            "success": True,
            "name": person_info.get("name"),
            "image": person_info.get("avatar"),
            "banner_image": person_info.get("banner_image"),
            "location": person_info.get("city") or person_info.get("location"),
            "headline": person_info.get("position"),
            "followers": person_info.get("followers"),
            "connections": person_info.get("connections"),
            "about": person_info.get("about"),
            "job_titles": [person_info.get("position")] if person_info.get("position") else [],
            "experience": person_info.get("experience", []),
            "education": (
                person_info.get("educations_details")
                or (person_info.get("education") if isinstance(person_info.get("education"), list) else [])
            ),
            "skills": person_info.get("skills", []),
            "articles": person_info.get("posts", []),
            "activity": person_info.get("activity", []),
            "publications": person_info.get("publications", []),
            "projects": person_info.get("projects", []),
            "recommendations": person_info.get("recommendations", []),
            "honors_and_awards": person_info.get("honors_and_awards", []),
            "similar_profiles": person_info.get("similar_profiles") or person_info.get("people_also_viewed", []),
            "linkedin_url": person_info.get("url"),
            "linkedin_id": person_info.get("linkedin_id"),
            "influencer": person_info.get("influencer"),
            "current_company": person_info.get("current_company"),
        }

        return profile

    def run_actor_async(self, input_data: dict) -> dict:
        """
        Start an actor run asynchronously.  Returns run metadata
        (including runId) so you can poll for results later.
        """
        validated = self._validate_input(input_data)

        url = f"{self.base_url}/acts/{self.actor_id}/runs"
        resp = self.session.post(url, json=validated)
        resp.raise_for_status()
        return resp.json()

    def get_run_status(self, run_id: str) -> dict:
        """Check the status of an actor run."""
        url = f"{self.base_url}/actor-runs/{run_id}"
        resp = self.session.get(url)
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
        params = {"format": fmt, "offset": offset}
        if limit is not None:
            params["limit"] = limit

        resp = self.session.get(url, params=params)
        resp.raise_for_status()

        if fmt == "json":
            return resp.json()
        return resp.text

    def get_run_dataset_items(self, run_id: str,
                              limit: Optional[int] = None,
                              offset: int = 0) -> list:
        """Convenience: get dataset items from a run's default dataset."""
        run_data = self.get_run_status(run_id)
        dataset_id = run_data["data"]["defaultDatasetId"]
        return self.get_dataset_items(dataset_id, limit=limit, offset=offset)

    def get_key_value_store_output(self, run_id: str) -> dict:
        """Get the full OUTPUT from the run's key-value store."""
        run_data = self.get_run_status(run_id)
        kv_store_id = run_data["data"]["defaultKeyValueStoreId"]
        url = f"{self.base_url}/key-value-stores/{kv_store_id}/records/OUTPUT"
        resp = self.session.get(url)
        resp.raise_for_status()
        return resp.json()

    # ── High-level convenience ────────────────
    def scrape_profile(self, linkedin_url: str,
                       use_cache: bool = True,
                       maximum_cache_age: int = 2592000) -> list:
        """
        One-call method: provide a LinkedIn profile URL and get back
        the full profile data.
        """
        input_data = {
            "url": linkedin_url,
            "use_cache": use_cache,
            "maximum_cache_age": maximum_cache_age,
        }
        return self.run_actor_sync(input_data)

    def scrape_profile_async(self, linkedin_url: str,
                             use_cache: bool = True,
                             maximum_cache_age: int = 2592000) -> dict:
        """
        Start an async scrape. Returns run metadata with runId.
        """
        input_data = {
            "url": linkedin_url,
            "use_cache": use_cache,
            "maximum_cache_age": maximum_cache_age,
        }
        return self.run_actor_async(input_data)

    # ── CSV / JSON export helpers ─────────────
    @staticmethod
    def flatten_profile(profile: dict) -> dict:
        """
        Flatten a profile dict for CSV export.
        Nested lists (experience, education, etc.) are JSON-serialized.
        """
        flat = {}
        for key, value in profile.items():
            if isinstance(value, (list, dict)):
                flat[key] = json.dumps(value, ensure_ascii=False)
            else:
                flat[key] = value
        return flat

    @staticmethod
    def profiles_to_csv(profiles: list) -> str:
        """Convert a list of profile dicts to a CSV string."""
        if not profiles:
            return ""

        flattened = [LinkedInProfileScraper.flatten_profile(p) for p in profiles]

        fieldnames = []
        seen = set()
        for p in flattened:
            for k in p.keys():
                if k not in seen:
                    fieldnames.append(k)
                    seen.add(k)

        buf = io.StringIO()
        writer = csv.DictWriter(buf, fieldnames=fieldnames,
                                extrasaction="ignore")
        writer.writeheader()
        writer.writerows(flattened)
        return buf.getvalue()

    @staticmethod
    def save_json(data: list | dict, filepath: str) -> str:
        """Save profile data to a JSON file and return the absolute path."""
        abs_path = os.path.abspath(filepath)
        with open(abs_path, "w", encoding="utf-8") as f:
            json.dump(data, f, indent=2, ensure_ascii=False)
        return abs_path

    @staticmethod
    def save_csv(profiles: list, filepath: str) -> str:
        """Save profiles to a CSV file and return the absolute path."""
        csv_text = LinkedInProfileScraper.profiles_to_csv(profiles)
        abs_path = os.path.abspath(filepath)
        with open(abs_path, "w", newline="", encoding="utf-8") as f:
            f.write(csv_text)
        return abs_path


# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
#  Flask REST API
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
app = Flask(__name__)
scraper = LinkedInProfileScraper(APIFY_API_KEY)


@app.route("/", methods=["GET"])
def index():
    """Health check / usage info."""
    return jsonify({
        "status": "ok",
        "service": "LinkedIn Profile Scraper",
        "endpoints": {
            "POST /scrape":            "Scrape a LinkedIn profile (JSON body)",
            "POST /scrape/csv":        "Scrape a profile and return CSV",
            "POST /scrape/save-json":  "Scrape a profile and save JSON to disk",
            "POST /scrape/save-csv":   "Scrape a profile and save CSV to disk",
            "POST /scrape/async":      "Start an async scrape (returns runId)",
            "GET  /run/<run_id>":      "Check status of an async run",
            "GET  /run/<run_id>/results": "Get results of a finished run",
            "GET  /run/<run_id>/output":  "Get full OUTPUT from key-value store",
        },
        "input_fields": {
            "url (string, required)": "Full LinkedIn profile URL",
            "use_cache (bool, optional)": "Use cached data (default: true)",
            "maximum_cache_age (int, optional)": "Max cache age in seconds (default: 2592000)",
        },
        "example_curl": (
            'curl -X POST http://localhost:5051/scrape '
            '-H "Content-Type: application/json" '
            '-d \'{"url":"https://www.linkedin.com/in/williamhgates",'
            '"use_cache":true,"maximum_cache_age":2592000}\''
        ),
    })


@app.route("/scrape", methods=["POST"])
def scrape_profile():
    """
    Scrape a LinkedIn profile synchronously.  Returns full profile JSON.
    Accepts: url (required), use_cache (optional), maximum_cache_age (optional).
    """
    body = request.get_json(force=True)
    if not body:
        return jsonify({"error": "Request body is required"}), 400

    try:
        profile = scraper.run_actor_sync(body)
        return jsonify(profile)
    except (ValueError, TypeError) as e:
        return jsonify({"error": str(e)}), 422
    except RuntimeError as e:
        return jsonify({"error": str(e)}), 500
    except requests.HTTPError as e:
        return jsonify({
            "error": "Apify API error",
            "details": str(e),
            "response": e.response.text if e.response else None,
        }), 502


@app.route("/scrape/csv", methods=["POST"])
def scrape_profile_csv():
    """
    Scrape a LinkedIn profile and return the data as a downloadable CSV.
    """
    body = request.get_json(force=True)
    if not body:
        return jsonify({"error": "Request body is required"}), 400

    try:
        profile = scraper.run_actor_sync(body)
        csv_text = LinkedInProfileScraper.profiles_to_csv([profile])
        return Response(
            csv_text,
            mimetype="text/csv",
            headers={"Content-Disposition": "attachment; filename=linkedin_profile.csv"},
        )
    except (ValueError, TypeError) as e:
        return jsonify({"error": str(e)}), 422
    except RuntimeError as e:
        return jsonify({"error": str(e)}), 500
    except requests.HTTPError as e:
        return jsonify({
            "error": "Apify API error",
            "details": str(e),
        }), 502


@app.route("/scrape/save-json", methods=["POST"])
def scrape_profile_save_json():
    """
    Scrape a LinkedIn profile and save the full JSON to disk.
    Optional query param: ?path=profile.json  (default: linkedin_profile.json)
    """
    body = request.get_json(force=True)
    if not body:
        return jsonify({"error": "Request body is required"}), 400

    filepath = request.args.get("path", "linkedin_profile.json")

    try:
        profile = scraper.run_actor_sync(body)
        saved_path = LinkedInProfileScraper.save_json(profile, filepath)
        return jsonify({
            "success": True,
            "saved_to": saved_path,
            "profile": profile,
        })
    except (ValueError, TypeError) as e:
        return jsonify({"error": str(e)}), 422
    except RuntimeError as e:
        return jsonify({"error": str(e)}), 500
    except requests.HTTPError as e:
        return jsonify({
            "error": "Apify API error",
            "details": str(e),
        }), 502


@app.route("/scrape/save-csv", methods=["POST"])
def scrape_profile_save_csv():
    """
    Scrape a LinkedIn profile and save to a CSV file on disk.
    Optional query param: ?path=profile.csv  (default: linkedin_profile.csv)
    """
    body = request.get_json(force=True)
    if not body:
        return jsonify({"error": "Request body is required"}), 400

    filepath = request.args.get("path", "linkedin_profile.csv")

    try:
        profile = scraper.run_actor_sync(body)
        saved_path = LinkedInProfileScraper.save_csv([profile], filepath)
        return jsonify({
            "success": True,
            "saved_to": saved_path,
            "profile": profile,
        })
    except (ValueError, TypeError) as e:
        return jsonify({"error": str(e)}), 422
    except RuntimeError as e:
        return jsonify({"error": str(e)}), 500
    except requests.HTTPError as e:
        return jsonify({
            "error": "Apify API error",
            "details": str(e),
        }), 502


@app.route("/scrape/async", methods=["POST"])
def start_async_scrape():
    """Start an async profile scrape. Returns run metadata with runId."""
    body = request.get_json(force=True)
    if not body:
        return jsonify({"error": "Request body is required"}), 400

    try:
        result = scraper.run_actor_async(body)
        run_id = result.get("data", {}).get("id")
        return jsonify({
            "message": "Actor run started",
            "runId": run_id,
            "full_response": result,
        })
    except (ValueError, TypeError) as e:
        return jsonify({"error": str(e)}), 422
    except RuntimeError as e:
        return jsonify({"error": str(e)}), 500
    except requests.HTTPError as e:
        return jsonify({
            "error": "Apify API error",
            "details": str(e),
        }), 502


@app.route("/run/<run_id>", methods=["GET"])
def check_run(run_id):
    """Check the status of an async run."""
    try:
        result = scraper.get_run_status(run_id)
        return jsonify(result)
    except requests.HTTPError as e:
        return jsonify({"error": str(e)}), 502


@app.route("/run/<run_id>/results", methods=["GET"])
def get_run_results(run_id):
    """Get dataset results from a finished run. Optional ?limit=N&offset=M."""
    limit = request.args.get("limit", type=int)
    offset = request.args.get("offset", default=0, type=int)

    try:
        items = scraper.get_run_dataset_items(run_id, limit=limit, offset=offset)
        return jsonify({"count": len(items), "profiles": items})
    except requests.HTTPError as e:
        return jsonify({"error": str(e)}), 502


@app.route("/run/<run_id>/output", methods=["GET"])
def get_run_output(run_id):
    """Get the full OUTPUT from the run's key-value store."""
    try:
        output = scraper.get_key_value_store_output(run_id)
        return jsonify(output)
    except requests.HTTPError as e:
        return jsonify({"error": str(e)}), 502


# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
#  Entry point
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
if __name__ == "__main__":
    print("=" * 65)
    print("  LinkedIn Profile Scraper API Server")
    print("  Running on http://localhost:5051")
    print("=" * 65)
    print()
    print("Quick-start curl commands:")
    print()
    print("1) Scrape a profile (JSON):")
    print('''   curl -s -X POST http://localhost:5051/scrape \\
     -H "Content-Type: application/json" \\
     -d '{
       "url": "https://www.linkedin.com/in/williamhgates",
       "use_cache": true,
       "maximum_cache_age": 2592000
     }' | python3 -m json.tool''')
    print()
    print("2) Scrape a profile with fresh data (no cache):")
    print('''   curl -s -X POST http://localhost:5051/scrape \\
     -H "Content-Type: application/json" \\
     -d '{
       "url": "https://www.linkedin.com/in/williamhgates",
       "use_cache": false
     }' | python3 -m json.tool''')
    print()
    print("3) Scrape & save to JSON file:")
    print('''   curl -s -X POST "http://localhost:5051/scrape/save-json?path=gates_profile.json" \\
     -H "Content-Type: application/json" \\
     -d '{
       "url": "https://www.linkedin.com/in/williamhgates",
       "use_cache": true
     }' | python3 -m json.tool''')
    print()
    print("4) Scrape & download CSV:")
    print('''   curl -s -X POST http://localhost:5051/scrape/csv \\
     -H "Content-Type: application/json" \\
     -d '{
       "url": "https://www.linkedin.com/in/williamhgates",
       "use_cache": true
     }' -o profile.csv''')
    print()
    print("5) Async scrape (get runId, then poll):")
    print('''   curl -s -X POST http://localhost:5051/scrape/async \\
     -H "Content-Type: application/json" \\
     -d '{
       "url": "https://www.linkedin.com/in/williamhgates",
       "use_cache": true,
       "maximum_cache_age": 2592000
     }' | python3 -m json.tool''')
    print()
    print("   # Then check status:")
    print("   curl -s http://localhost:5051/run/<RUN_ID> | python3 -m json.tool")
    print()
    print("   # Get results when done:")
    print("   curl -s http://localhost:5051/run/<RUN_ID>/results | python3 -m json.tool")
    print()
    print("   # Get full key-value store output:")
    print("   curl -s http://localhost:5051/run/<RUN_ID>/output | python3 -m json.tool")
    print()
    print("=" * 65)

    app.run(host="0.0.0.0", port=5051, debug=True)

