import json
from pathlib import Path
from datetime import datetime

KB_DIR = Path(__file__).parent.parent / "sdp_knowledge_base"


def load_kb_from_disk() -> dict:
    """
    Scan sdp_knowledge_base/ and return {stem: content} for every .md file found.
    The stem (filename without extension) is the domain ID.
    """
    KB_DIR.mkdir(exist_ok=True)
    kb = {}
    for md_file in KB_DIR.glob("*.md"):
        try:
            kb[md_file.stem] = md_file.read_text(encoding="utf-8").strip()
        except OSError:
            pass
    return kb


def save_domain_to_kb(domain_id: str, content: str) -> Path:
    """
    Persist a domain's knowledge to sdp_knowledge_base/{domain_id}.md.
    Prepends a metadata header (timestamp) so reviewers know when it was saved.
    Returns the path of the written file.
    """
    KB_DIR.mkdir(exist_ok=True)
    header = (
        f"<!-- saved: {datetime.utcnow().strftime('%Y-%m-%dT%H:%M:%SZ')} -->\n\n"
    )
    path = KB_DIR / f"{domain_id}.md"
    path.write_text(header + content.strip(), encoding="utf-8")
    return path


def list_kb_domains() -> list:
    """Return sorted list of domain IDs currently in the knowledge base."""
    KB_DIR.mkdir(exist_ok=True)
    return sorted(p.stem for p in KB_DIR.glob("*.md"))
