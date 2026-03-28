---
name: hooks
description: >
  Lifecycle hooks for Claude-powered apps and Claude Code projects. Use this skill
  whenever implementing pre-tool validation, post-tool formatting, session lifecycle
  events, guardrails, automated linting, permission routing, or any deterministic
  action that must fire 100% of the time. CLAUDE.md is advisory (~80% compliance);
  hooks are deterministic (100%). If something must happen every time — formatting,
  security checks, validation — make it a hook.
---

# Hooks Skill

Hooks are shell commands or LLM prompts that fire at specific points in the
lifecycle. Unlike CLAUDE.md instructions which are advisory, hooks are deterministic
and always execute.

## The Golden Rule

> CLAUDE.md is guidance Claude *should* follow. Hooks are code that *will* run.
> Use CLAUDE.md for preferences. Use hooks for requirements.

## Hook Events (Claude Code)

| Event              | Fires When                          | Use Cases                                    |
|--------------------|-------------------------------------|----------------------------------------------|
| `SessionStart`     | New session or resume               | Load context, set env vars, check deps       |
| `PreToolUse`       | Before any tool executes            | Validate paths, block destructive ops        |
| `PostToolUse`      | After any tool completes            | Auto-format, lint, type-check, log           |
| `Stop`             | Claude finishes responding          | Verify output, nudge continuation, TTS       |
| `SubagentStop`     | Subagent finishes                   | Aggregate results, notify                    |
| `PreCompact`       | Before context compaction           | Backup transcript, preserve key info         |
| `InstructionsLoaded` | CLAUDE.md or rules loaded         | Observability, audit                         |

## Configuration Pattern

Hooks live in `.claude/settings.json`:

```json
{
  "hooks": {
    "PreToolUse": [
      {
        "matcher": "Edit|Write",
        "hooks": [
          {
            "type": "command",
            "command": "echo 'Validating edit target...'"
          }
        ]
      }
    ],
    "PostToolUse": [
      {
        "matcher": "Write(*.ts)|Write(*.tsx)",
        "hooks": [
          {
            "type": "command",
            "command": "npx prettier --write \"$CLAUDE_FILE_PATH\""
          }
        ]
      },
      {
        "matcher": "Write(*.py)",
        "hooks": [
          {
            "type": "command",
            "command": "python -m black \"$CLAUDE_FILE_PATH\""
          }
        ]
      }
    ],
    "Stop": [
      {
        "matcher": "",
        "hooks": [
          {
            "type": "command",
            "command": ".claude/hooks/verify-output.sh"
          }
        ]
      }
    ]
  }
}
```

## Essential Hook Recipes

### 1. Auto-Format on Every Write
```json
{
  "PostToolUse": [{
    "matcher": "Write(*.js)|Write(*.ts)|Write(*.jsx)|Write(*.tsx)",
    "hooks": [{ "type": "command", "command": "npx prettier --write \"$CLAUDE_FILE_PATH\"" }]
  }]
}
```

### 2. Block Writes to Protected Files
```json
{
  "PreToolUse": [{
    "matcher": "Write(.env*)|Write(production.*)|Write(*.key)|Write(*.pem)",
    "hooks": [{ "type": "command", "command": "echo 'BLOCKED: Cannot write to protected files' && exit 1" }]
  }]
}
```

### 3. Type-Check After TypeScript Edits
```json
{
  "PostToolUse": [{
    "matcher": "Write(*.ts)|Write(*.tsx)",
    "hooks": [{ "type": "command", "command": "npx tsc --noEmit 2>&1 | head -20" }]
  }]
}
```

### 4. Security Scan via LLM Hook
```json
{
  "PreToolUse": [{
    "matcher": "Bash(*)",
    "hooks": [{
      "type": "prompt",
      "prompt": "Review this bash command for security risks. If it contains rm -rf /, curl piped to sh, or writes to system directories, respond with BLOCK. Otherwise respond with ALLOW."
    }]
  }]
}
```

### 5. Session Context Loader
```json
{
  "SessionStart": [{
    "matcher": "startup",
    "hooks": [{
      "type": "command",
      "command": "git log --oneline -5 && echo '---' && git diff --stat HEAD~1"
    }]
  }]
}
```

## Hooks for Web Applications (Non-Claude-Code)

For your own Claude-powered apps, implement the same pattern as middleware:

```javascript
// hooks/index.js — Lifecycle hook system for your app

class HookEngine {
  constructor() {
    this.hooks = {
      preRequest:  [],   // Before Claude API call
      postRequest: [],   // After Claude API response
      preToolUse:  [],   // Before MCP tool execution
      postToolUse: [],   // After MCP tool result
      onError:     [],   // On any error
      onStream:    [],   // On each streaming chunk
    };
  }

  register(event, fn) {
    this.hooks[event].push(fn);
  }

  async run(event, context) {
    for (const hook of this.hooks[event]) {
      const result = await hook(context);
      if (result?.block) return { blocked: true, reason: result.reason };
    }
    return { blocked: false };
  }
}

// Usage
const hooks = new HookEngine();

// Block requests mentioning production databases
hooks.register("preToolUse", async (ctx) => {
  if (ctx.toolName.includes("database") && ctx.args.target === "production") {
    return { block: true, reason: "Production DB access requires approval" };
  }
});

// Log all API costs
hooks.register("postRequest", async (ctx) => {
  const cost = estimateTokenCost(ctx.response.usage);
  await db.query("INSERT INTO api_costs (conversation_id, tokens, cost) VALUES ($1, $2, $3)",
    [ctx.conversationId, ctx.response.usage.output_tokens, cost]);
});

// Auto-sanitize PII from responses
hooks.register("postRequest", async (ctx) => {
  ctx.response.text = sanitizePII(ctx.response.text);
});
```

## Hook Composition: Command → Agent → Skill

The recommended pattern from Anthropic:

1. **Commands** (`/my-command`) — User-triggered entry points
2. **Agents** (`.claude/agents/*.md`) — Specialized subagent system prompts  
3. **Skills** (`.claude/skills/*.md`) — Knowledge loaded on demand
4. **Hooks** (`.claude/settings.json`) — Deterministic guardrails

Commands invoke agents. Agents use skills. Hooks enforce rules around all of them.
