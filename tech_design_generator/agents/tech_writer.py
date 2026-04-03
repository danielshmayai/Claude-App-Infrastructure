"""
Agent 3 — Tech Writer
Compiles all prior agent outputs and the enriched Knowledge Base into a polished
High-Level Design (HLD) document with Mermaid.js diagrams.

Enforces the golden rule: reuse existing SDP infrastructure — never invent new components.
"""
import os
from langchain_google_genai import ChatGoogleGenerativeAI
from langchain_core.messages import HumanMessage

from graph.state import TechDesignState


def _get_llm() -> ChatGoogleGenerativeAI:
    return ChatGoogleGenerativeAI(
        model="gemini-1.5-pro",
        google_api_key=os.environ["GOOGLE_API_KEY"],
        temperature=0.3,
        convert_system_message_to_human=True,
    )


def _build_prompt(state: TechDesignState) -> str:
    kb_text = "\n\n".join(
        f"### {domain_id.upper()}\n{content}"
        for domain_id, content in state.get("knowledge_base", {}).items()
    ) or "*(No knowledge base entries.)*"

    return f"""You are a principal technical writer creating a High-Level Design (HLD) document for an SDP platform feature.

## Source Materials

### Functional Design
{state.get("functional_design", "*(not provided)*")}

### Developer Notes
{state.get("developer_notes", "*(not provided)*")}

### SDP Knowledge Base
{kb_text}

### Gap Analysis (Agent 1 output)
{state.get("gaps_analysis", "*(not available)*")}

### Architectural Guardrail Review (Agent 2 output)
{state.get("guardrail_check", "*(not available)*")}

## Critical Requirements
- Section 6 (Infrastructure Requirements) MUST explicitly list which existing SDP components are reused and for what purpose. Never propose new infrastructure unless the Functional Design explicitly demands it.
- Section 3 MUST include a Mermaid.js `flowchart TD` diagram.
- Section 4 MUST include a Mermaid.js `sequenceDiagram`.
- ALL violations flagged in the Guardrail Review must be addressed in the relevant sections.
- ALL High and Medium severity gaps from the Gap Analysis must be resolved.

## Required Output Structure

Produce the complete document below. Do not truncate any section.

---

# High-Level Design: [Extract feature name from Functional Design]

## 1. Executive Summary
[2-3 paragraphs: what the feature does, why it is needed, how it fits into the SDP platform, key design decisions]

## 2. System Architecture Overview
[Narrative description of the overall architecture. Include a table listing every component involved.]

| Component | Type | Purpose | Owner |
|-----------|------|---------|-------|
| ...       | ...  | ...     | ...   |

## 3. Component Design

```mermaid
flowchart TD
    %% Replace with the actual component interaction diagram
    Client([Client]) --> GW[API Gateway]
    GW --> SVC[Feature Service]
    SVC --> DB[(SDP Database)]
    SVC --> AUTH[SDP SSO]
```

[Detailed description of each component: responsibilities, interfaces, data owned]

## 4. Data Flow

```mermaid
sequenceDiagram
    %% Replace with the actual sequence for the primary happy path
    participant C as Client
    participant GW as API Gateway
    participant SVC as Feature Service
    participant DB as SDP Database
    C->>GW: Request (with auth token)
    GW->>SVC: Forward (validated)
    SVC->>DB: Query/Persist
    DB-->>SVC: Result
    SVC-->>GW: Response
    GW-->>C: 200 OK
```

[Narrative walkthrough of each flow: happy path, error paths, async paths]

## 5. API Contract

| Method | Path | Request Body | Response | Auth Required | Notes |
|--------|------|-------------|----------|---------------|-------|
| ...    | ...  | ...         | ...      | Yes/No        | ...   |

## 6. Infrastructure Requirements

> **Golden Rule**: Reuse existing SDP infrastructure. Do not introduce new databases, storage, or services unless explicitly required by the Functional Design.

| Requirement | Existing SDP Component | Usage |
|-------------|----------------------|-------|
| ...         | ...                  | ...   |

[If any new infrastructure is unavoidable, justify it explicitly here.]

## 7. Security Considerations
- **Authentication**: [How SDP SSO/OAuth is used]
- **Authorisation**: [Permission model, RBAC/ABAC]
- **Input Validation**: [What is validated, where]
- **Secrets Management**: [No hardcoded secrets; reference SDP secrets vault]
- **Audit Logging**: [What events are logged and where]

## 8. Error Handling & Edge Cases

| Scenario | Expected Behaviour | Recovery Strategy |
|----------|-------------------|------------------|
| ...      | ...               | ...              |

[Address ALL High and Medium gaps from the Gap Analysis.]

## 9. Scalability & Performance
- **Bottlenecks**: [Identified bottlenecks and mitigations]
- **Caching Strategy**: [What is cached, TTL, cache invalidation]
- **Load Projections**: [Expected RPS/TPS at launch and 12-month forecast]
- **Database**: [Query optimisation, indexing strategy]

## 10. Open Questions / Risks

| Question / Risk | Owner | Due Date | Status |
|-----------------|-------|----------|--------|
| ...             | ...   | ...      | Open   |

---
*Generated by Tech Design Generator — review before submitting for Architect approval.*
"""


def tech_writer_node(state: TechDesignState) -> dict:
    """LangGraph node — runs Tech Writer and updates state with final HLD."""
    llm = _get_llm()
    prompt = _build_prompt(state)
    response = llm.invoke([HumanMessage(content=prompt)])
    return {
        "final_hld": response.content,
        "current_step": "hld_complete",
    }
