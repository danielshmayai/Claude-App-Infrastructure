import json
from pathlib import Path

CONFIG_PATH = Path(__file__).parent.parent / "config" / "domains.json"


def load_domain_config(config_path: Path = CONFIG_PATH) -> list:
    """
    Load domain definitions from config/domains.json.
    Returns a list of domain dicts, each with: id, display_name, keywords,
    copilot_prompt_template, evaluation_criteria.

    To add a new domain: edit config/domains.json — no code changes needed.
    """
    with open(config_path, encoding="utf-8") as f:
        data = json.load(f)
    return data.get("domains", [])


def detect_domains_in_text(
    text: str,
    knowledge_base: dict,
    domain_config: list,
) -> list:
    """
    For each domain in domain_config, check whether any keyword appears in `text`
    AND the domain is not already present in `knowledge_base`.

    Returns a sorted list of domain IDs that are referenced but missing from the KB.
    Sorting ensures stable widget key ordering in the Streamlit HITL panel.
    """
    text_lower = text.lower()
    missing = []
    for domain in domain_config:
        domain_id = domain["id"]
        if domain_id in knowledge_base:
            continue  # Already have knowledge — skip
        if any(kw in text_lower for kw in domain["keywords"]):
            missing.append(domain_id)
    return sorted(missing)


def get_domain_by_id(domain_id: str, domain_config: list) -> dict:
    """Return the domain definition dict for a given ID, or {} if not found."""
    for d in domain_config:
        if d["id"] == domain_id:
            return d
    return {}


def build_copilot_prompt(domain: dict, notes_excerpt: str) -> str:
    """
    Fill in the copilot_prompt_template for a domain with the notes excerpt.
    Falls back to a generic prompt if the template is missing.
    """
    template = domain.get(
        "copilot_prompt_template",
        f'Describe the {domain.get("display_name", domain["id"])} system for SDP platform.\n'
        f'Developer notes context: "{notes_excerpt}"',
    )
    return template.replace("{notes_excerpt}", notes_excerpt[:400])
