"""
Agent 1 — Gap Analyzer
Compares the Functional Design, developer notes, and the populated Knowledge Base.
Identifies missing error handling, scalability gaps, and infrastructure alignment issues.
"""
import os
from langchain_google_genai import ChatGoogleGenerativeAI
from langchain_core.messages import HumanMessage

from graph.state import TechDesignState


def _get_llm() -> ChatGoogleGenerativeAI:
    return ChatGoogleGenerativeAI(
        model="gemini-1.5-pro",
        google_api_key=os.environ["GOOGLE_API_KEY"],
        temperature=0.2,
        convert_system_message_to_human=True,
    )


def _build_prompt(state: TechDesignState) -> str:
    kb_text = "\n\n".join(
        f"### {domain_id.upper()}\n{content}"
        for domain_id, content in state.get("knowledge_base", {}).items()
    ) or "*(No knowledge base entries loaded.)*"

    return f"""You are a senior solutions architect performing a gap analysis for a technical design.

## Functional Design
{state.get("functional_design", "*(not provided)*")}

## Developer Notes
{state.get("developer_notes", "*(not provided)*")}

## SDP Knowledge Base
{kb_text}

## Your Task
Identify ALL gaps between the developer notes and a production-ready technical design.
Analyse each of the following gap categories:
1. **Error Handling** — What happens when downstream services fail, timeout, or return unexpected data?
2. **Scalability** — Does the design handle 10x the expected load? Any bottlenecks?
3. **Infrastructure Alignment** — Does anything contradict existing SDP infrastructure patterns?
4. **Integration** — Missing service dependencies, undocumented API contracts, undeclared consumers?
5. **Security** — Authentication, authorisation, input validation, secrets management?
6. **Data Consistency** — Transaction boundaries, eventual consistency, idempotency?
7. **Observability** — Logging, metrics, alerting, distributed tracing?

## Output Format
For EACH gap found, output exactly:

**GAP-[N]: [Short Title]**
- **Category**: [error_handling | scalability | infra | integration | security | data | observability]
- **Description**: [1-2 sentences explaining the gap]
- **Impact**: [High | Medium | Low]
- **Recommendation**: [Specific, actionable fix]

After all gaps, output a Markdown summary table:

| # | Title | Category | Impact |
|---|-------|----------|--------|
| GAP-1 | ... | ... | High |

End with a one-paragraph **Overall Assessment** of the design's readiness.
"""


def gap_analyzer_node(state: TechDesignState) -> dict:
    """LangGraph node — runs Gap Analyzer and updates state."""
    llm = _get_llm()
    prompt = _build_prompt(state)
    response = llm.invoke([HumanMessage(content=prompt)])
    return {
        "gaps_analysis": response.content,
        "current_step": "gaps_analyzed",
    }
