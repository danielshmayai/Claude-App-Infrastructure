---
name: claude-app-infrastructure
description: >
  Master skill for building Claude-powered applications with MCP integration.
  Use this skill whenever starting a new Claude app project, scaffolding infrastructure,
  setting up MCP server connections, configuring model routing, or building the backend/frontend
  for an AI-powered application. Also trigger when the user asks about best practices for
  Claude API usage, conversation management, skill architecture, or production deployment
  of Claude-based tools.
---

# Claude App Infrastructure — Master Skill

This is the root skill for the Claude App Infrastructure framework. It coordinates
all sub-skills and provides the high-level architecture for building production
Claude-powered applications.

## Architecture Overview

```
┌─────────────────────────────────────────────────────────┐
│                    Frontend (React/HTML)                 │
│         Chat UI · File Upload · Tool Results             │
└──────────────────────┬──────────────────────────────────┘
                       │ SSE / WebSocket
┌──────────────────────▼──────────────────────────────────┐
│                   Backend (Node/Python)                  │
│  ┌──────────┐  ┌──────────────┐  ┌───────────────────┐  │
│  │ Router   │→ │ Skill Engine │→ │ Claude API Client  │  │
│  │ (intent) │  │ (discovery)  │  │ (messages endpoint)│  │
│  └──────────┘  └──────────────┘  └────────┬──────────┘  │
│                                           │              │
│  ┌────────────────────────────────────────▼──────────┐  │
│  │              MCP Orchestrator                      │  │
│  │  ┌─────────┐ ┌──────────┐ ┌────────┐ ┌─────────┐ │  │
│  │  │ Octane  │ │ Calendar │ │ Gmail  │ │ Custom  │ │  │
│  │  │ MCP     │ │ MCP      │ │ MCP    │ │ MCP     │ │  │
│  │  └─────────┘ └──────────┘ └────────┘ └─────────┘ │  │
│  └───────────────────────────────────────────────────┘  │
│                                                          │
│  ┌─────────────┐  ┌───────────┐  ┌───────────────────┐  │
│  │ Conversation│  │ Auth      │  │ File Processor    │  │
│  │ Store (PG)  │  │ Manager   │  │ (docs/images)     │  │
│  └─────────────┘  └───────────┘  └───────────────────┘  │
└──────────────────────────────────────────────────────────┘
```

## Project Structure

```
claude-app-infrastructure/
├── CONFIG.md                    ← Central configuration reference
├── SKILL.md                     ← This file (master skill)
│
├── skills/                      ← Modular skill library
│   ├── octane/SKILL.md          ← ALM Octane operations
│   ├── claude-api/SKILL.md      ← Anthropic API patterns
│   ├── mcp-orchestrator/SKILL.md ← MCP server coordination
│   ├── file-processor/SKILL.md  ← Document handling
│   └── auth/SKILL.md            ← Authentication flows
│
├── config/                      ← Runtime configuration
│   ├── mcp-registry.json        ← MCP server definitions
│   ├── model-router.json        ← Model selection rules
│   └── skills-manifest.json     ← Auto-generated skill index
│
├── templates/                   ← Starter templates
│   ├── backend-node/            ← Express + Claude API starter
│   ├── backend-python/          ← FastAPI + Claude API starter
│   └── frontend-react/          ← React + chat UI starter
│
├── scripts/                     ← Dev and build utilities
│   ├── scaffold.sh              ← Generate new project from template
│   ├── discover-skills.sh       ← Scan and index skills
│   └── health-check.sh          ← Verify MCP server connectivity
│
└── references/                  ← Deep-dive documentation
    ├── mcp-patterns.md          ← MCP integration patterns
    ├── conversation-mgmt.md     ← Conversation persistence strategies
    └── deployment.md            ← Production deployment guide
```

## Quick Start Workflow

1. **Read CONFIG.md** — Understand all configuration options
2. **Pick your template** — Node or Python backend, React frontend
3. **Configure MCP servers** — Edit `config/mcp-registry.json` for your tools
4. **Write project-specific skills** — Add to `skills/` following the pattern
5. **Run scaffold** — `./scripts/scaffold.sh my-new-app`
6. **Develop** — Skills are hot-reloaded during development

## When to Read Sub-Skills

| You want to...                          | Read this skill                       |
|-----------------------------------------|---------------------------------------|
| Connect to ALM Octane                   | `skills/octane/SKILL.md`              |
| Call the Claude API correctly           | `skills/claude-api/SKILL.md`          |
| Coordinate multiple MCP servers         | `skills/mcp-orchestrator/SKILL.md`    |
| Process uploaded files (PDF, DOCX, etc) | `skills/file-processor/SKILL.md`      |
| Implement OAuth / PKCE / JWT            | `skills/auth/SKILL.md`               |
| Add lifecycle hooks and guardrails      | `skills/hooks/SKILL.md`              |
| Build multi-agent systems               | `skills/agents/SKILL.md`             |
| Reduce token costs (98.7% savings)      | `skills/token-optimization/SKILL.md` |
| Write evals and test AI outputs         | `skills/testing/SKILL.md`            |
| Manage memory and context               | `skills/memory-context/SKILL.md`     |
| Secure the application                  | `skills/security/SKILL.md`           |
| Deploy to production with CI/CD         | `skills/deployment/SKILL.md`         |
| Optimize latency and performance        | `skills/performance/SKILL.md`        |
| Build feedback loops and self-improve   | `skills/self-improvement/SKILL.md`   |

## Key Design Principles

**Skills are self-contained.** Each skill folder has everything needed to execute
its capability — instructions, scripts, references, and templates. No implicit
dependencies between skills.

**Config is centralized.** All environment variables, MCP server URLs, model
selections, and feature flags live in CONFIG.md and `.env`. Skills read from
config, never hardcode values.

**MCP servers are lazy-attached.** Don't attach all MCP servers to every Claude
API call. The MCP Orchestrator skill classifies intent first, then attaches only
the servers needed for that request. This saves latency and tokens.

**Models are right-sized.** Use Haiku for routing and classification, Sonnet for
most work, Opus for complex reasoning. The model router in config defines the rules.

**Conversations are persistent.** Claude has no memory between API calls. Your
backend must store and replay conversation history. See `references/conversation-mgmt.md`.

**Errors are graceful.** Every MCP call can fail. Every API call can timeout. Build
retry logic and fallback chains as defined in CONFIG.md.
