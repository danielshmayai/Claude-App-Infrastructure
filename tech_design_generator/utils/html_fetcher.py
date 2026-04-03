import os
import requests
from markdownify import markdownify
from bs4 import BeautifulSoup


def fetch_and_convert_url(url: str, api_key: str = "") -> tuple:
    """
    Fetch HTML from `url` (with optional Bearer token) and convert to Markdown.
    Returns (markdown_str, error_str). On success error_str is "".
    On failure markdown_str is "" and error_str contains the message.
    """
    try:
        headers = {}
        if api_key:
            headers["Authorization"] = f"Bearer {api_key}"
        resp = requests.get(url, headers=headers, timeout=15)
        resp.raise_for_status()
        # Strip nav/header/footer noise before converting
        soup = BeautifulSoup(resp.text, "html.parser")
        for tag in soup.select("nav, header, footer, script, style, [role='navigation']"):
            tag.decompose()
        body = soup.find("main") or soup.find("article") or soup.find("body") or soup
        md = markdownify(str(body), heading_style="ATX", strip=["a"]).strip()
        return md, ""
    except requests.exceptions.ConnectionError:
        return "", f"Connection failed: could not reach {url}"
    except requests.exceptions.Timeout:
        return "", f"Request timed out after 15 s: {url}"
    except requests.exceptions.HTTPError as e:
        return "", f"HTTP {e.response.status_code}: {e.response.reason} — {url}"
    except Exception as e:
        return "", f"Unexpected error fetching URL: {e}"


def check_sdp_connectivity(url: str, api_key: str = "") -> tuple:
    """
    Lightweight HEAD/GET probe to verify SDP is reachable and the key is valid.
    Returns (is_accessible: bool, error_message: str).
    """
    if not url:
        return False, "No SDP URL provided."
    try:
        headers = {}
        if api_key:
            headers["Authorization"] = f"Bearer {api_key}"
        resp = requests.get(url, headers=headers, timeout=10)
        resp.raise_for_status()
        return True, ""
    except requests.exceptions.ConnectionError:
        return False, f"Cannot connect to SDP at {url}. Check your network or VPN."
    except requests.exceptions.Timeout:
        return False, f"SDP connection timed out ({url})."
    except requests.exceptions.HTTPError as e:
        code = e.response.status_code
        if code == 401:
            return False, "SDP returned 401 Unauthorized. Check your SDP_API_KEY."
        if code == 403:
            return False, "SDP returned 403 Forbidden. Your key may lack read permissions."
        return False, f"SDP returned HTTP {code}: {e.response.reason}."
    except Exception as e:
        return False, f"Unexpected error probing SDP: {e}"


def compile_manual_fd(fields: dict) -> str:
    """
    Convert the structured manual-HITL field responses into a Markdown
    Functional Design document that the 3 agents can consume.
    """
    lines = ["# Functional Design (manually entered)\n"]
    label_map = {
        "feature_name":        "## Feature Name",
        "feature_description": "## Feature Description",
        "business_goal":       "## Business Goal / User Story",
        "acceptance_criteria": "## Acceptance Criteria",
        "out_of_scope":        "## Out of Scope",
        "dependencies":        "## Known Dependencies & Integrations",
    }
    for field_id, heading in label_map.items():
        value = fields.get(field_id, "").strip()
        if value:
            lines.append(f"{heading}\n\n{value}\n")
    return "\n".join(lines)
