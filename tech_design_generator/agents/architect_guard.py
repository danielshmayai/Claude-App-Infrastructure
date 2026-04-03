"""
Agent 2 — Architect Guard
Cross-references the Gap Analyzer output with local Architectural Guardrails (.md file).
Flags any design decisions that violate SDP architectural rules.
"""
import os
from pathlib import Path
from langchain_google_genai import ChatGoogleGenerativeAI
from langchain_core.messages import HumanMessage

from graph.state import TechDesignState

GUARDRAILS_FILE = Path(__file__).parent.parent / "guardrails" / "architecture_rules.md"


def _get_llm() -> ChatGoogleGenerativeAI:
    return ChatGoogleGenerativeAI(
        model="gemini-1.5-pro",
        google_api_key=os.environ["GOOGLE_API_KEY"],
        temperature=0.1,
        convert_system_message_to_human=True,
    )


def _load_guardrails() -> str:
    try:
        return GUARDRAILS_FILE.read_text(encoding="utf-8")
    except OSError:
        return "*(Guardrails file not found — skipping rule enforcement.)*"


def _build_prompt(state: TechDesignState, guardrails: str) -> str:
    return f"""You are an architecture governance reviewer enforcing SDP architectural standards.
Your job is to review the proposed design against each rule and flag violations clearly.

## Architectural Rules (Non-Negotiable)
{guardrails}

## Gap Analysis Results (from Agent 1)
{state.get("gaps_analysis", "*(not available)*")}

## Developer Notes
{state.get("developer_notes", "*(not provided)*")}

## Functional Design Summary
{state.get("functional_design", "*(not provided)*")[:2000]}

## Your Task
Review the proposed design against EACH numbered rule listed above.

For EACH rule, output EXACTLY one of:

**COMPLIANT: [RULE-NNN]**
✅ [One sentence confirming what in the design satisfies this rule]

**VIOLATION: [RULE-NNN]**
❌ **Rule**: [Quote the rule verbatim]
❌ **What Was Proposed**: [Specific element from notes or gaps that violates the rule]
❌ **Why This Violates**: [Clear, specific explanation]
❌ **Required Correction**: [Exact change needed before this design can be approved]

After evaluating all rules, output:

## Compliance Scorecard
X / Y rules compliant

## BLOCKERS (Must Fix Before HLD Approval)
List only VIOLATION items here. If none, write "No blockers — design is compliant."

## Recommendations
Non-blocking suggestions to further align with SDP best practices.
"""


def architect_guard_node(state: TechDesignState) -> dict:
    """LangGraph node — runs Architect Guard and updates state."""
    llm = _get_llm()
    guardrails = _load_guardrails()
    prompt = _build_prompt(state, guardrails)
    response = llm.invoke([HumanMessage(content=prompt)])
    return {
        "guardrail_check": response.content,
        "current_step": "guardrails_checked",
    }
