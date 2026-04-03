"""
Non-agent LangGraph nodes:
  - check_sdp_access_node    : probe SDP; set sdp_accessible flag
  - sdp_manual_hitl_node     : interrupt() to collect FD manually when SDP unreachable
  - load_knowledge_base_node : read sdp_knowledge_base/*.md into state
  - detect_missing_domains_node : keyword-match notes against KB (config-driven)
  - hitl_node                : interrupt() to collect Copilot Bridge Prompt answers
  - evaluate_hitl_node       : Gemini scores each answer; loops if insufficient
"""
import os
import json
from datetime import datetime
from langchain_google_genai import ChatGoogleGenerativeAI
from langchain_core.messages import HumanMessage
from langgraph.types import interrupt

from graph.state import TechDesignState
from utils.knowledge_base import load_kb_from_disk, save_domain_to_kb
from utils.domain_detector import (
    load_domain_config,
    detect_domains_in_text,
    get_domain_by_id,
    build_copilot_prompt,
)
from utils.html_fetcher import check_sdp_connectivity, fetch_and_convert_url, compile_manual_fd

MAX_HITL_ITERATIONS = 5


# ─────────────────────────────────────────────────────────────────────────────
# Helpers
# ─────────────────────────────────────────────────────────────────────────────

def _get_llm(model: str = "gemini-1.5-flash") -> ChatGoogleGenerativeAI:
    return ChatGoogleGenerativeAI(
        model=model,
        google_api_key=os.environ["GOOGLE_API_KEY"],
        temperature=0.1,
        convert_system_message_to_human=True,
    )


def _append_log(state: TechDesignState, node: str, message: str) -> list:
    log = list(state.get("step_log") or [])
    log.append({
        "timestamp": datetime.utcnow().strftime("%H:%M:%S"),
        "node": node,
        "message": message,
    })
    return log


# ─────────────────────────────────────────────────────────────────────────────
# Phase 0 — SDP Access Check
# ─────────────────────────────────────────────────────────────────────────────

def check_sdp_access_node(state: TechDesignState) -> dict:
    """
    Probe SDP connectivity.
    If the developer already supplied `functional_design` directly (Option B paste),
    we skip the probe and mark sdp_accessible=True so the graph moves forward.
    """
    # If FD was already pasted in, no need to probe SDP
    if state.get("functional_design", "").strip():
        log = _append_log(state, "check_sdp_access_node", "FD provided directly — SDP probe skipped.")
        return {
            "sdp_accessible": True,
            "sdp_access_error": "",
            "current_step": "sdp_skipped",
            "step_log": log,
        }

    url = state.get("sdp_url", "").strip()
    api_key = os.environ.get("SDP_API_KEY", "")

    if not url:
        log = _append_log(state, "check_sdp_access_node", "No SDP URL — manual FD entry required.")
        return {
            "sdp_accessible": False,
            "sdp_access_error": "No SDP URL provided and no Functional Design was pasted.",
            "current_step": "sdp_unreachable",
            "step_log": log,
        }

    accessible, error = check_sdp_connectivity(url, api_key)
    if accessible:
        md, fetch_error = fetch_and_convert_url(url, api_key)
        if fetch_error:
            log = _append_log(state, "check_sdp_access_node", f"SDP reachable but fetch failed: {fetch_error}")
            return {
                "sdp_accessible": False,
                "sdp_access_error": fetch_error,
                "current_step": "sdp_unreachable",
                "step_log": log,
            }
        log = _append_log(state, "check_sdp_access_node", "SDP reachable — FD fetched and converted.")
        return {
            "sdp_accessible": True,
            "sdp_access_error": "",
            "functional_design": md,
            "current_step": "sdp_fetched",
            "step_log": log,
        }

    log = _append_log(state, "check_sdp_access_node", f"SDP unreachable: {error}")
    return {
        "sdp_accessible": False,
        "sdp_access_error": error,
        "current_step": "sdp_unreachable",
        "step_log": log,
    }


# ─────────────────────────────────────────────────────────────────────────────
# Phase 0b — Manual FD HITL (when SDP is unreachable)
# ─────────────────────────────────────────────────────────────────────────────

def sdp_manual_hitl_node(state: TechDesignState) -> dict:
    """
    Pause the graph so the Streamlit UI can display a structured form asking
    for all feature information needed to build the FD.
    The interrupt value carries the field definitions for the UI to render.
    On resume, manual_data is a {field_id: value} dict.
    """
    manual_data = interrupt({
        "type": "sdp_manual",
        "reason": state.get("sdp_access_error", "SDP is not accessible."),
        "fields": [
            {"id": "feature_name",        "label": "Feature Name",                        "required": True,  "multiline": False},
            {"id": "feature_description", "label": "Feature Description",                 "required": True,  "multiline": True},
            {"id": "business_goal",       "label": "Business Goal / User Story",          "required": True,  "multiline": True},
            {"id": "acceptance_criteria", "label": "Acceptance Criteria",                 "required": True,  "multiline": True},
            {"id": "out_of_scope",        "label": "Out of Scope (optional)",             "required": False, "multiline": True},
            {"id": "dependencies",        "label": "Known Dependencies & Integrations",   "required": False, "multiline": True},
        ],
    })

    if not isinstance(manual_data, dict):
        manual_data = {}

    fd_markdown = compile_manual_fd(manual_data)
    log = _append_log(state, "sdp_manual_hitl_node", "Manual FD collected from developer.")
    return {
        "functional_design": fd_markdown,
        "sdp_manual_inputs": manual_data,
        "current_step": "fd_manual_collected",
        "step_log": log,
    }


# ─────────────────────────────────────────────────────────────────────────────
# Phase 1 — Load Knowledge Base
# ─────────────────────────────────────────────────────────────────────────────

def load_knowledge_base_node(state: TechDesignState) -> dict:
    kb = load_kb_from_disk()
    msg = f"{len(kb)} domain(s) loaded: {', '.join(kb.keys()) or 'none'}"
    log = _append_log(state, "load_knowledge_base_node", msg)
    return {
        "knowledge_base": kb,
        "current_step": "kb_loaded",
        "step_log": log,
    }


# ─────────────────────────────────────────────────────────────────────────────
# Phase 2 — Detect Missing Domains
# ─────────────────────────────────────────────────────────────────────────────

def detect_missing_domains_node(state: TechDesignState) -> dict:
    domain_config = load_domain_config()
    notes = state.get("developer_notes", "") + " " + state.get("functional_design", "")
    missing = detect_domains_in_text(notes, state.get("knowledge_base", {}), domain_config)
    msg = f"Missing domains: {missing}" if missing else "All referenced domains are in the KB."
    log = _append_log(state, "detect_missing_domains_node", msg)
    return {
        "missing_domains": missing,
        "hitl_iteration": 0,
        "hitl_feedback": {},
        "hitl_refined_prompts": {},
        "hitl_sufficient": not missing,
        "current_step": "domains_detected",
        "step_log": log,
    }


# ─────────────────────────────────────────────────────────────────────────────
# Phase 3 — Iterative KB HITL
# ─────────────────────────────────────────────────────────────────────────────

def hitl_node(state: TechDesignState) -> dict:
    """
    Pause graph to collect Copilot Bridge Prompt answers for each missing domain.
    On re-entry (after evaluate_hitl says insufficient), uses refined prompts.
    """
    missing = state.get("missing_domains", [])
    if not missing:
        log = _append_log(state, "hitl_node", "No missing domains — HITL skipped.")
        return {"current_step": "hitl_skipped", "step_log": log}

    domain_config = load_domain_config()
    notes_excerpt = (state.get("developer_notes", "") or "")[:400]

    # Build per-domain prompts: refined on iteration > 0, base otherwise
    refined = state.get("hitl_refined_prompts") or {}
    feedback = state.get("hitl_feedback") or {}
    iteration = state.get("hitl_iteration", 0)

    prompts = {}
    for domain_id in missing:
        if domain_id in refined:
            prompts[domain_id] = refined[domain_id]
        else:
            domain_def = get_domain_by_id(domain_id, domain_config)
            prompts[domain_id] = build_copilot_prompt(domain_def, notes_excerpt)

    # Pause — Streamlit will render the HITL panel and resume with {domain_id: answer}
    copilot_responses = interrupt({
        "type": "kb_hitl",
        "missing_domains": missing,
        "prompts": prompts,
        "feedback": feedback,
        "iteration": iteration,
    })

    if not isinstance(copilot_responses, dict):
        copilot_responses = {}

    # Persist each response to disk and merge into KB
    for domain_id, content in copilot_responses.items():
        if content and content.strip():
            save_domain_to_kb(domain_id, content)

    updated_kb = {**state.get("knowledge_base", {}), **copilot_responses}
    new_iteration = iteration + 1
    log = _append_log(
        state, "hitl_node",
        f"Iteration {new_iteration}: collected answers for {list(copilot_responses.keys())}."
    )
    return {
        "hitl_responses": copilot_responses,
        "knowledge_base": updated_kb,
        "hitl_iteration": new_iteration,
        "current_step": "hitl_collected",
        "step_log": log,
    }


# ─────────────────────────────────────────────────────────────────────────────
# Phase 4 — Evaluate HITL Sufficiency (Gemini-powered)
# ─────────────────────────────────────────────────────────────────────────────

def evaluate_hitl_node(state: TechDesignState) -> dict:
    """
    Use Gemini Flash to evaluate whether each domain's KB response is sufficient
    to produce a solid technical design. If not, generate a refined Copilot prompt
    and loop back to hitl_node. Cap at MAX_HITL_ITERATIONS.
    """
    iteration = state.get("hitl_iteration", 0)
    responses = state.get("hitl_responses") or {}
    missing = state.get("missing_domains", [])

    # No responses or cap reached → move on
    if not responses or not missing:
        log = _append_log(state, "evaluate_hitl_node", "No HITL responses to evaluate — proceeding.")
        return {"hitl_sufficient": True, "current_step": "hitl_evaluated", "step_log": log}

    if iteration >= MAX_HITL_ITERATIONS:
        log = _append_log(
            state, "evaluate_hitl_node",
            f"Max iterations ({MAX_HITL_ITERATIONS}) reached — proceeding with available KB."
        )
        return {"hitl_sufficient": True, "current_step": "hitl_evaluated", "step_log": log}

    domain_config = load_domain_config()
    llm = _get_llm("gemini-1.5-flash")

    evaluation_results = {}
    for domain_id in missing:
        domain_def = get_domain_by_id(domain_id, domain_config)
        criteria = domain_def.get("evaluation_criteria", "The response must be detailed and accurate.")
        answer = responses.get(domain_id, "")

        prompt = f"""You are evaluating whether an AI assistant's answer about an SDP platform domain is sufficient to write a technical design.

## Domain: {domain_def.get("display_name", domain_id)}

## Evaluation Criteria
{criteria}

## Developer Feature Context
{state.get("developer_notes", "")[:300]}

## Answer Provided
{answer}

## Your Task
Respond with a JSON object ONLY (no markdown, no explanation):
{{
  "sufficient": true | false,
  "missing_info": "Comma-separated list of what is still missing, or empty string if sufficient",
  "refined_prompt": "A more specific follow-up prompt to get the missing information, or empty string if sufficient"
}}"""

        try:
            resp = llm.invoke([HumanMessage(content=prompt)])
            raw = resp.content.strip().lstrip("```json").lstrip("```").rstrip("```").strip()
            result = json.loads(raw)
            evaluation_results[domain_id] = {
                "sufficient": bool(result.get("sufficient", False)),
                "missing": result.get("missing_info", ""),
                "refined_prompt": result.get("refined_prompt", ""),
            }
        except Exception:
            # If evaluation fails, treat as sufficient to avoid infinite loops
            evaluation_results[domain_id] = {"sufficient": True, "missing": "", "refined_prompt": ""}

    all_sufficient = all(v["sufficient"] for v in evaluation_results.values())
    still_missing = [d for d, v in evaluation_results.items() if not v["sufficient"]]
    feedback = {d: evaluation_results[d]["missing"] for d in still_missing}
    refined = {d: evaluation_results[d]["refined_prompt"] for d in still_missing}

    status = "All domain responses approved." if all_sufficient else f"Still insufficient: {still_missing}"
    log = _append_log(state, "evaluate_hitl_node", f"Iteration {iteration}: {status}")

    return {
        "hitl_sufficient": all_sufficient,
        "hitl_feedback": feedback,
        "hitl_refined_prompts": refined,
        "missing_domains": still_missing,
        "current_step": "hitl_evaluated",
        "step_log": log,
    }
