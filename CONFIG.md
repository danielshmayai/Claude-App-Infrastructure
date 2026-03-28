# Claude App Infrastructure — Configuration Guide

This document is the central configuration reference for the Claude App Infrastructure.
Every skill, MCP server, and service reads from this configuration hierarchy.

## Environment Configuration

All environment-specific values live in `.env` files. Never hardcode secrets or workspace IDs.

```
# .env.example — Copy to .env and fill in your values

# ── Anthropic API ──────────────────────────────────────────
ANTHROPIC_API_KEY=sk-ant-...
CLAUDE_MODEL_PRIMARY=claude-sonnet-4-20250514
CLAUDE_MODEL_FAST=claude-haiku-4-5-20251001
CLAUDE_MODEL_ADVANCED=claude-opus-4-6
CLAUDE_MAX_TOKENS=4096

# ── MCP Servers ────────────────────────────────────────────
MCP_OCTANE_URL=http://localhost:8080/mcp
MCP_OCTANE_SHARED_SPACE_ID=1001
MCP_OCTANE_WORKSPACE_ID=1003

MCP_GOOGLE_CALENDAR_URL=https://gcal.mcp.claude.com/mcp
MCP_GMAIL_URL=https://gmail.mcp.claude.com/mcp

# ── Database ───────────────────────────────────────────────
DATABASE_URL=postgresql://user:pass@localhost:5432/claude_app
REDIS_URL=redis://localhost:6379

# ── Auth ───────────────────────────────────────────────────
OAUTH_CLIENT_ID=
OAUTH_CLIENT_SECRET=
JWT_SECRET=change-me-in-production

# ── App ────────────────────────────────────────────────────
APP_PORT=3000
APP_ENV=development
LOG_LEVEL=debug
```

## MCP Server Registry

The MCP registry defines all available tool servers. Each entry specifies the server's
URL, authentication method, available tools, and when to attach it to a request.

```json
{
  "servers": [
    {
      "name": "octane",
      "url": "${MCP_OCTANE_URL}",
      "auth": "none",
      "tools": ["get_defect", "get_feature", "get_story", "create_comment", "fetch_My_Work_Items"],
      "attach_when": ["defect", "feature", "story", "work item", "octane", "ALM"],
      "defaults": {
        "sharedSpaceId": "${MCP_OCTANE_SHARED_SPACE_ID}",
        "workSpaceId": "${MCP_OCTANE_WORKSPACE_ID}"
      }
    },
    {
      "name": "google-calendar",
      "url": "${MCP_GOOGLE_CALENDAR_URL}",
      "auth": "oauth2",
      "tools": ["list_events", "create_event", "update_event", "delete_event"],
      "attach_when": ["calendar", "meeting", "schedule", "event", "availability"]
    },
    {
      "name": "gmail",
      "url": "${MCP_GMAIL_URL}",
      "auth": "oauth2",
      "tools": ["search_messages", "read_message", "create_draft", "read_thread"],
      "attach_when": ["email", "mail", "inbox", "message", "draft", "gmail"]
    }
  ]
}
```

## Model Selection Strategy

Not every request needs the most powerful model. Route intelligently:

| Task Type              | Model                | Reason                            |
|------------------------|----------------------|-----------------------------------|
| Intent classification  | claude-haiku-4-5     | Fast, cheap, great for routing    |
| Tool selection/routing | claude-haiku-4-5     | Simple decision-making            |
| Code generation        | claude-sonnet-4-6    | Strong coding, good cost balance  |
| Complex reasoning      | claude-opus-4-6      | Deep analysis, multi-step logic   |
| Document analysis      | claude-sonnet-4-6    | Good with long context            |
| Creative content       | claude-opus-4-6      | Nuanced, high-quality output      |
| Quick Q&A              | claude-haiku-4-5     | Sub-second responses              |

## Skill Discovery

Skills are discovered at startup by scanning the `skills/` directory. Each skill folder
must contain a `SKILL.md` with YAML frontmatter (name, description). The description
drives when the skill is triggered — make it specific and slightly "pushy" to avoid
under-triggering.

```
skills/
├── octane/SKILL.md          → ALM Octane defect/feature/story operations
├── claude-api/SKILL.md      → Direct Anthropic API patterns
├── mcp-orchestrator/SKILL.md → Multi-server MCP coordination
├── file-processor/SKILL.md  → Document ingestion and transformation
└── auth/SKILL.md            → OAuth and authentication flows
```

## Conversation Management

Claude is stateless between API calls. The infrastructure handles conversation persistence:

1. **Message Store** — Full conversation history in PostgreSQL
2. **Context Window** — Rolling window of recent messages + system prompt + relevant skill
3. **State Injection** — App state serialized into the system prompt per request
4. **Token Budget** — Reserve tokens for: system prompt (~2K), skills (~1K), tools (~1K), conversation history (remaining)

## Error Handling Strategy

```
Retry Policy:
  - MCP server errors  → 3 retries, exponential backoff (1s, 2s, 4s)
  - Anthropic API 429  → Respect Retry-After header
  - Anthropic API 500  → 2 retries with 5s delay
  - Tool timeout       → 30s default, configurable per tool
  
Fallback Chain:
  1. Primary model fails → Retry with same model
  2. Still fails → Downgrade model tier (opus → sonnet → haiku)
  3. MCP server unreachable → Skip tool, inform user
  4. All fails → Return graceful error with context
```

## Security Checklist

- [ ] API keys in environment variables only, never in code
- [ ] OAuth tokens encrypted at rest
- [ ] Rate limiting on all public endpoints
- [ ] Input sanitization before passing to Claude
- [ ] Output filtering for PII before displaying
- [ ] MCP server connections over HTTPS in production
- [ ] JWT tokens with short expiry (15min access, 7d refresh)
- [ ] CORS restricted to known origins
