from typing import TypedDict, Optional


class TechDesignState(TypedDict):
    # ── Phase 0: SDP Access ────────────────────────────────────────────────
    sdp_url: str                    # URL to fetch the Functional Design from
    sdp_accessible: bool            # True if SDP responded successfully
    sdp_access_error: str           # Error message when SDP is unreachable
    sdp_manual_inputs: dict         # {field_id: value} from manual FD HITL form

    # ── Core inputs ────────────────────────────────────────────────────────
    functional_design: str          # Markdown FD (from SDP fetch OR manual HITL)
    developer_notes: str            # Raw developer notes

    # ── Knowledge Base ─────────────────────────────────────────────────────
    knowledge_base: dict            # {domain_id: content} loaded from sdp_knowledge_base/
    missing_domains: list           # domain IDs detected in notes but absent from KB

    # ── Iterative HITL (KB enrichment) ────────────────────────────────────
    hitl_responses: dict            # {domain_id: copilot_answer} latest round
    hitl_iteration: int             # current loop count (max 5)
    hitl_feedback: dict             # {domain_id: "what is still missing"} from evaluator
    hitl_refined_prompts: dict      # {domain_id: refined_prompt} from evaluator
    hitl_sufficient: bool           # True when all domain responses pass evaluation

    # ── Agent outputs ──────────────────────────────────────────────────────
    gaps_analysis: str              # Agent 1 — Gap Analyzer output
    guardrail_check: str            # Agent 2 — Architect Guard output
    final_hld: str                  # Agent 3 — Tech Writer output

    # ── UI plumbing ────────────────────────────────────────────────────────
    current_step: str               # Node name driving progress visualization
    step_log: list                  # [{timestamp, node, message}] for step log panel
