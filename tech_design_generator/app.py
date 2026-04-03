"""
Tech Design Generator
─────────────────────
Streamlit UI + LangGraph multi-agent pipeline.
Converts developer notes + Functional Design → polished High-Level Design (HLD).

Run:
    streamlit run app.py
"""
import os
import sys
import uuid
from datetime import datetime
from pathlib import Path

import streamlit as st
import streamlit.components.v1 as components
from dotenv import load_dotenv
from langgraph.types import Command

# ── Make sure the project root is on sys.path so relative imports work ───────
ROOT = Path(__file__).parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

load_dotenv()

from graph import build_graph, TechDesignState
from utils import fetch_and_convert_url, load_domain_config, get_domain_by_id

# ─────────────────────────────────────────────────────────────────────────────
# Constants
# ─────────────────────────────────────────────────────────────────────────────

NODE_META = {
    "check_sdp_access":      {"label": "Check SDP Access",           "short": "SDP Check"},
    "sdp_manual_hitl":       {"label": "HITL: Manual Feature Input",  "short": "Manual FD"},
    "load_knowledge_base":   {"label": "Load Knowledge Base",         "short": "Load KB"},
    "detect_missing_domains":{"label": "Detect Missing Domains",      "short": "Detect Domains"},
    "hitl":                  {"label": "HITL: Collect KB Knowledge",  "short": "KB HITL"},
    "evaluate_hitl":         {"label": "Evaluate Answer Sufficiency", "short": "Evaluate"},
    "gap_analyzer":          {"label": "Agent 1 — Gap Analyzer",      "short": "Gap Analyzer"},
    "architect_guard":       {"label": "Agent 2 — Architect Guard",   "short": "Arch Guard"},
    "tech_writer":           {"label": "Agent 3 — Tech Writer",       "short": "Tech Writer"},
}

# Maps current_step value → which node is currently "active"
STEP_TO_NODE = {
    "starting":             "check_sdp_access",
    "sdp_skipped":          "check_sdp_access",
    "sdp_fetched":          "check_sdp_access",
    "sdp_unreachable":      "check_sdp_access",
    "fd_manual_collected":  "sdp_manual_hitl",
    "kb_loaded":            "load_knowledge_base",
    "domains_detected":     "detect_missing_domains",
    "hitl_skipped":         "hitl",
    "hitl_collected":       "hitl",
    "hitl_evaluated":       "evaluate_hitl",
    "gaps_analyzed":        "gap_analyzer",
    "guardrails_checked":   "architect_guard",
    "hld_complete":         "tech_writer",
}

NODE_ORDER = list(NODE_META.keys())

COLOR = {
    "done":    "#22c55e",
    "active":  "#f59e0b",
    "paused":  "#ef4444",
    "pending": "#94a3b8",
}
ICON = {"done": "✅", "active": "⏳", "paused": "⏸", "pending": "⬜"}


# ─────────────────────────────────────────────────────────────────────────────
# Session State Bootstrap
# ─────────────────────────────────────────────────────────────────────────────

def init_session():
    defaults = {
        "graph":             None,
        "thread_id":         str(uuid.uuid4()),
        "app_phase":         "input",
        "interrupt_data":    None,
        "hitl_inputs":       {},
        "sdp_manual_inputs": {},
        "final_output":      None,
        "step_log":          [],
        "current_step":      "",
        "fd_input":          "",
        "dn_input":          "",
        "sdp_url_input":     "",
        "fetched_fd":        "",
        "error_msg":         "",
    }
    for k, v in defaults.items():
        if k not in st.session_state:
            st.session_state[k] = v

    if st.session_state.graph is None:
        st.session_state.graph = build_graph()


# ─────────────────────────────────────────────────────────────────────────────
# Graph Execution Helpers
# ─────────────────────────────────────────────────────────────────────────────

def _config():
    return {"configurable": {"thread_id": st.session_state.thread_id}}


def run_graph_initial(functional_design: str, developer_notes: str, sdp_url: str):
    """Invoke the graph for the first time."""
    initial_state = TechDesignState(
        sdp_url=sdp_url,
        sdp_accessible=False,
        sdp_access_error="",
        sdp_manual_inputs={},
        functional_design=functional_design,
        developer_notes=developer_notes,
        knowledge_base={},
        missing_domains=[],
        hitl_responses={},
        hitl_iteration=0,
        hitl_feedback={},
        hitl_refined_prompts={},
        hitl_sufficient=False,
        gaps_analysis="",
        guardrail_check="",
        final_hld="",
        current_step="starting",
        step_log=[],
    )
    result = st.session_state.graph.invoke(initial_state, _config())
    _handle_result(result)


def resume_graph(resume_payload: dict):
    """Resume the graph after an interrupt."""
    result = st.session_state.graph.invoke(Command(resume=resume_payload), _config())
    _handle_result(result)


def _handle_result(result: dict):
    """Decode graph result and update session state."""
    # Sync step_log from state
    graph_state = st.session_state.graph.get_state(_config())
    if graph_state and graph_state.values:
        st.session_state.step_log = graph_state.values.get("step_log") or []
        st.session_state.current_step = graph_state.values.get("current_step", "")

    if "__interrupt__" in result:
        interrupt_value = result["__interrupt__"][0].value
        itype = interrupt_value.get("type", "")
        if itype == "sdp_manual":
            st.session_state.interrupt_data = interrupt_value
            st.session_state.app_phase = "sdp_manual_hitl"
        else:
            st.session_state.interrupt_data = interrupt_value
            st.session_state.app_phase = "hitl"
    else:
        st.session_state.final_output = result.get("final_hld", "")
        st.session_state.app_phase = "done"


def reset_session():
    keys_to_clear = [
        "graph", "thread_id", "app_phase", "interrupt_data",
        "hitl_inputs", "sdp_manual_inputs", "final_output",
        "step_log", "current_step", "fd_input", "dn_input",
        "sdp_url_input", "fetched_fd", "error_msg",
    ]
    for k in keys_to_clear:
        if k in st.session_state:
            del st.session_state[k]
    st.session_state.thread_id = str(uuid.uuid4())
    st.session_state.graph = build_graph()
    st.session_state.app_phase = "input"


# ─────────────────────────────────────────────────────────────────────────────
# Flow Visualization
# ─────────────────────────────────────────────────────────────────────────────

def _node_status(node_id: str) -> str:
    """Determine the visual status of a node based on current_step and app_phase."""
    phase = st.session_state.app_phase
    current_step = st.session_state.current_step
    active_node = STEP_TO_NODE.get(current_step, "")

    # HITL pauses
    if phase == "sdp_manual_hitl" and node_id == "sdp_manual_hitl":
        return "paused"
    if phase == "hitl" and node_id == "hitl":
        return "paused"

    current_idx = NODE_ORDER.index(node_id) if node_id in NODE_ORDER else 99
    active_idx  = NODE_ORDER.index(active_node) if active_node in NODE_ORDER else -1

    if phase == "done" or current_idx < active_idx:
        return "done"
    if node_id == active_node:
        return "active" if phase not in ("hitl", "sdp_manual_hitl") else "done"
    return "pending"


def build_flow_mermaid() -> str:
    """Generate a Mermaid flowchart string reflecting current node statuses."""
    hitl_iteration = 0
    graph_state = st.session_state.graph.get_state(_config()) if st.session_state.graph else None
    if graph_state and graph_state.values:
        hitl_iteration = graph_state.values.get("hitl_iteration", 0)

    statuses = {nid: _node_status(nid) for nid in NODE_ORDER}

    def node_def(nid):
        label = NODE_META[nid]["short"]
        s = statuses[nid]
        icon = {"done": "✔", "active": "▶", "paused": "⏸", "pending": "○"}.get(s, "○")
        return f'  {nid}["{icon} {label}"]'

    lines = ["flowchart TD"]
    for nid in NODE_ORDER:
        lines.append(node_def(nid))

    # Edges
    lines += [
        "  check_sdp_access -->|SDP OK| load_knowledge_base",
        "  check_sdp_access -->|No Access| sdp_manual_hitl",
        "  sdp_manual_hitl --> load_knowledge_base",
        "  load_knowledge_base --> detect_missing_domains",
        "  detect_missing_domains --> hitl",
        "  hitl --> evaluate_hitl",
        "  evaluate_hitl -->|Sufficient| gap_analyzer",
        "  evaluate_hitl -->|Need More| hitl",
        "  gap_analyzer --> architect_guard",
        "  architect_guard --> tech_writer",
    ]

    # classDef per status
    for status, color in COLOR.items():
        lines.append(f"  classDef {status} fill:{color},color:#fff,stroke:none")

    # Apply classes
    for nid, s in statuses.items():
        lines.append(f"  class {nid} {s}")

    # Annotate HITL loop count
    if hitl_iteration > 0:
        lines.append(f'  hitl:::paused')

    return "\n".join(lines)


def render_flow_panel():
    """Render the live LangGraph flow diagram + step log in the left column."""
    st.subheader("Pipeline Progress")

    mermaid_src = build_flow_mermaid()
    html = f"""
    <div style="background:#0f172a;border-radius:8px;padding:12px;">
    <script type="module">
      import mermaid from 'https://cdn.jsdelivr.net/npm/mermaid@10/dist/mermaid.esm.min.mjs';
      mermaid.initialize({{startOnLoad:true, theme:'dark', flowchart:{{curve:'basis'}}}});
    </script>
    <div class="mermaid" style="background:#0f172a;">
{mermaid_src}
    </div>
    </div>
    """
    components.html(html, height=520, scrolling=True)

    # Step log
    step_log = st.session_state.get("step_log") or []
    if step_log:
        st.markdown("**Step Log**")
        phase_icon = {"done": "✅", "active": "⏳", "paused": "⏸", "pending": "⬜"}
        log_lines = []
        for entry in step_log:
            node_label = NODE_META.get(entry.get("node", ""), {}).get("label", entry.get("node", ""))
            log_lines.append(f"`{entry['timestamp']}` **{node_label}** — {entry['message']}")
        st.markdown("\n\n".join(log_lines))


# ─────────────────────────────────────────────────────────────────────────────
# UI Panels
# ─────────────────────────────────────────────────────────────────────────────

def render_input_sidebar():
    with st.sidebar:
        st.image("https://img.shields.io/badge/Tech%20Design-Generator-6366f1?style=for-the-badge", width=220)
        st.markdown("### Functional Design")
        input_mode = st.radio(
            "Source", ["Paste HTML / Markdown", "Fetch from URL"],
            key="input_mode_radio", label_visibility="collapsed"
        )

        functional_design = ""
        sdp_url = ""

        if input_mode == "Fetch from URL":
            sdp_url = st.text_input(
                "SDP / Feature URL",
                key="sdp_url_input",
                placeholder="https://your-sdp/feature/123",
            )
            api_key = os.environ.get("SDP_API_KEY", "")
            if st.button("Fetch & Preview", use_container_width=True):
                if sdp_url:
                    with st.spinner("Fetching..."):
                        md, err = fetch_and_convert_url(sdp_url, api_key)
                    if err:
                        st.error(err)
                    else:
                        st.session_state.fetched_fd = md
                        st.success("Fetched — preview below.")
                else:
                    st.warning("Enter a URL first.")
            fetched = st.session_state.get("fetched_fd", "")
            if fetched:
                st.text_area("Preview (first 600 chars)", fetched[:600], height=120, disabled=True)
            functional_design = fetched
        else:
            functional_design = st.text_area(
                "Paste HTML or Markdown",
                height=200,
                key="fd_paste_area",
                placeholder="Paste the Functional Design HTML or Markdown here...",
            )

        st.markdown("### Developer Notes")
        developer_notes = st.text_area(
            "Your raw notes",
            height=160,
            key="dev_notes_area",
            placeholder=(
                "Describe what you are building.\n"
                "Mention: authentication, file uploads, APIs, licenses, etc."
            ),
        )

        st.divider()
        ready = bool(developer_notes.strip())
        if st.button("Generate Tech Design", type="primary", use_container_width=True, disabled=not ready):
            st.session_state.fd_input = functional_design.strip()
            st.session_state.dn_input = developer_notes.strip()
            st.session_state.sdp_url_input = sdp_url.strip()
            st.session_state.app_phase = "running"
            st.rerun()

        if not ready:
            st.caption("Enter developer notes to enable generation.")


def render_welcome():
    st.markdown("""
## Welcome to the Tech Design Generator

This tool converts your raw developer notes and a Functional Design
into a polished **High-Level Design (HLD)** document — complete with
Mermaid.js architecture diagrams.

### How it works

| Phase | What happens |
|-------|-------------|
| 0 | SDP connectivity check — or manual feature input if SDP is unavailable |
| 1 | Knowledge Base loaded from `sdp_knowledge_base/` |
| 2 | Your notes are scanned for domain keywords |
| 3 | **HITL** — missing domains trigger Copilot Bridge Prompts |
| 3b | Gemini evaluates your answers; re-prompts if insufficient |
| 4 | Agent 1 — Gap Analyzer |
| 5 | Agent 2 — Architect Guard (guardrail enforcement) |
| 6 | Agent 3 — Tech Writer (final HLD + Mermaid diagrams) |

Fill in the **sidebar** on the left to get started.
""")


def render_sdp_manual_hitl_panel():
    """Collect Functional Design manually when SDP is unreachable."""
    data = st.session_state.interrupt_data or {}
    reason = data.get("reason", "SDP is not accessible.")
    fields = data.get("fields", [])

    st.warning(f"SDP Unreachable: {reason}")
    st.markdown(
        "Please fill in the feature details below. "
        "This information will be used as the Functional Design."
    )

    inputs = st.session_state.sdp_manual_inputs or {}
    required_ids = [f["id"] for f in fields if f.get("required")]

    for field in fields:
        fid = field["id"]
        label = field["label"]
        is_req = field.get("required", False)
        multiline = field.get("multiline", True)
        star = " *" if is_req else ""
        if multiline:
            inputs[fid] = st.text_area(f"{label}{star}", value=inputs.get(fid, ""), height=100, key=f"sdp_{fid}")
        else:
            inputs[fid] = st.text_input(f"{label}{star}", value=inputs.get(fid, ""), key=f"sdp_{fid}")
    st.session_state.sdp_manual_inputs = inputs

    all_required_filled = all(inputs.get(fid, "").strip() for fid in required_ids)
    if st.button("Submit Feature Details", type="primary", disabled=not all_required_filled, use_container_width=True):
        st.session_state.app_phase = "resuming"
        st.session_state._resume_payload = dict(inputs)
        st.rerun()

    if not all_required_filled:
        st.caption("Fill all required fields (*) to continue.")


def render_hitl_panel():
    """Iterative KB HITL — Copilot Bridge Prompts with sufficiency feedback."""
    data = st.session_state.interrupt_data or {}
    missing = data.get("missing_domains", [])
    prompts = data.get("prompts", {})
    feedback = data.get("feedback", {})
    iteration = data.get("iteration", 0)

    total = len(missing)
    domain_config = load_domain_config()

    st.warning(f"Knowledge Base incomplete — {total} domain(s) need input.")
    if iteration > 0:
        st.info(f"Iteration {iteration + 1} / 5 — Gemini found gaps in your previous answers. "
                "Refined prompts are shown below.")

    # Progress indicator
    approved_count = 0
    graph_state = st.session_state.graph.get_state(_config()) if st.session_state.graph else None
    if graph_state and graph_state.values:
        all_domains = graph_state.values.get("missing_domains", missing)
        prev_responses = graph_state.values.get("hitl_responses") or {}
        approved_count = sum(
            1 for d in all_domains
            if d not in missing and d in prev_responses
        )
    if total > 0:
        st.progress(approved_count / (approved_count + total), text=f"{approved_count} approved / {total} remaining")

    inputs = st.session_state.hitl_inputs or {}

    for domain_id in sorted(missing):
        domain_def = get_domain_by_id(domain_id, domain_config)
        display_name = domain_def.get("display_name", domain_id)
        fb = feedback.get(domain_id, "")
        copilot_prompt = prompts.get(domain_id, f"Describe the {display_name} system for SDP.")

        with st.expander(f"Domain: {display_name}", expanded=True):
            if fb:
                st.error(f"Previous answer was insufficient: **{fb}**")

            st.markdown("**Copilot Bridge Prompt** — copy this into GitHub Copilot or any AI assistant:")
            st.code(copilot_prompt, language="text")
            st.caption("Paste the AI assistant's response below:")
            inputs[domain_id] = st.text_area(
                f"Response for {display_name}",
                value=inputs.get(domain_id, ""),
                height=180,
                key=f"hitl_{domain_id}_{iteration}",
                placeholder="Paste the AI assistant's answer here...",
            )

    st.session_state.hitl_inputs = inputs
    all_filled = all(inputs.get(d, "").strip() for d in missing)

    if st.button("Save & Continue", type="primary", disabled=not all_filled, use_container_width=True):
        st.session_state.app_phase = "resuming"
        st.session_state._resume_payload = {
            d: inputs[d] for d in missing if inputs.get(d, "").strip()
        }
        st.rerun()

    if not all_filled:
        st.caption("Fill in all domain responses to continue.")


def render_output_panel():
    hld = st.session_state.final_output or ""
    st.success("HLD generated successfully!")

    # Inject Mermaid rendering for diagrams in the HLD output
    mermaid_html = f"""
    <script type="module">
      import mermaid from 'https://cdn.jsdelivr.net/npm/mermaid@10/dist/mermaid.esm.min.mjs';
      mermaid.initialize({{startOnLoad:true, theme:'default'}});
    </script>
    <style>
      .hld-output {{ font-family: sans-serif; line-height:1.6; color:#1e293b; }}
      pre.mermaid {{ background:none!important; }}
    </style>
    <div class="hld-output">
    """
    # Convert fenced mermaid blocks to <pre class="mermaid"> for the CDN to render
    import re
    hld_for_html = re.sub(
        r"```mermaid\s*([\s\S]*?)```",
        lambda m: f'<pre class="mermaid">{m.group(1).strip()}</pre>',
        hld,
    )
    # Convert remaining markdown to minimal HTML (headings, bold, tables)
    # Use st.markdown for the full Markdown rendering alongside mermaid component
    mermaid_html += hld_for_html + "</div>"

    # Render Mermaid diagrams via component
    components.html(mermaid_html, height=800, scrolling=True)

    # Also render the raw markdown (headings/tables/text) via st.markdown
    hld_no_mermaid = re.sub(r"```mermaid[\s\S]*?```", "*(Diagram rendered above)*", hld)
    with st.expander("View raw Markdown output", expanded=False):
        st.markdown(hld_no_mermaid)

    col1, col2 = st.columns(2)
    with col1:
        st.download_button(
            label="Download HLD (.md)",
            data=hld,
            file_name="tech_design_hld.md",
            mime="text/markdown",
            use_container_width=True,
        )
    with col2:
        if st.button("Start New Design", use_container_width=True):
            reset_session()
            st.rerun()


# ─────────────────────────────────────────────────────────────────────────────
# Main
# ─────────────────────────────────────────────────────────────────────────────

def main():
    st.set_page_config(
        page_title="Tech Design Generator",
        page_icon="🏗️",
        layout="wide",
        initial_sidebar_state="expanded",
    )

    init_session()
    phase = st.session_state.app_phase

    # ── Sidebar is always the input panel ────────────────────────────────────
    if phase == "input":
        render_input_sidebar()

    # ── Two-column layout once pipeline is active ─────────────────────────────
    if phase == "input":
        render_welcome()
    else:
        left_col, right_col = st.columns([4, 6])

        with left_col:
            render_flow_panel()

        with right_col:
            if phase == "running":
                with st.spinner("Starting pipeline..."):
                    try:
                        run_graph_initial(
                            st.session_state.fd_input,
                            st.session_state.dn_input,
                            st.session_state.sdp_url_input,
                        )
                    except Exception as e:
                        st.session_state.app_phase = "error"
                        st.session_state.error_msg = str(e)
                st.rerun()

            elif phase == "resuming":
                with st.spinner("Resuming pipeline..."):
                    payload = st.session_state.pop("_resume_payload", {})
                    try:
                        resume_graph(payload)
                    except Exception as e:
                        st.session_state.app_phase = "error"
                        st.session_state.error_msg = str(e)
                st.rerun()

            elif phase == "sdp_manual_hitl":
                st.subheader("Feature Details Required")
                render_sdp_manual_hitl_panel()

            elif phase == "hitl":
                st.subheader("Knowledge Base Enrichment")
                render_hitl_panel()

            elif phase == "done":
                render_output_panel()

            elif phase == "error":
                st.error(f"Pipeline error: {st.session_state.error_msg}")
                if st.button("Reset and try again"):
                    reset_session()
                    st.rerun()


if __name__ == "__main__":
    main()
