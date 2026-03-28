---
name: mcp-orchestrator
description: >
  Skill for coordinating multiple MCP servers in a single application. Use this skill
  when building a backend that needs to route requests to different MCP servers based on
  user intent, attach multiple MCP servers to a single Claude API call, handle MCP server
  failures gracefully, or optimize which tools to expose per request. Also trigger when
  the user asks about MCP architecture, tool routing, or multi-tool orchestration patterns.
---

# MCP Orchestrator Skill

The MCP Orchestrator is the intelligence layer that decides which MCP servers to attach
to each Claude API call. Attaching all servers to every request wastes tokens and adds
latency. This skill defines the patterns for smart routing.

## Architecture

```
User Message
    │
    ▼
┌──────────────┐
│ Intent        │  ← Haiku classifies what the user wants
│ Classifier    │
└──────┬───────┘
       │ { intents: ["defect", "schedule"] }
       ▼
┌──────────────┐
│ Server        │  ← Maps intents → MCP servers from registry
│ Selector      │
└──────┬───────┘
       │ [octane-mcp, google-calendar]
       ▼
┌──────────────┐
│ Claude API    │  ← Only selected servers attached
│ Call          │
└──────────────┘
```

## Intent Classification

Use the fast model (Haiku) to classify user intent before the main call:

```javascript
async function classifyIntent(userMessage) {
  const response = await callClaude({
    model: process.env.CLAUDE_MODEL_FAST,
    messages: [{ role: "user", content: userMessage }],
    system: `Classify the user's intent into one or more categories.
      Respond ONLY with a JSON array of strings, no other text.
      Categories: defect, feature, story, work-item, calendar, email,
      file-processing, code, general-chat, analysis
      Example: ["defect", "email"]`
  });

  const text = response.content[0].text.replace(/```json|```/g, "").trim();
  return JSON.parse(text);
}
```

## Server Selection from Registry

```javascript
const registry = require("../config/mcp-registry.json");

function selectServers(intents) {
  const selected = new Set();

  for (const server of registry.servers) {
    const matches = server.attach_when.some(keyword =>
      intents.some(intent =>
        intent.toLowerCase().includes(keyword.toLowerCase())
      )
    );
    if (matches) selected.add(server);
  }

  return [...selected].map(s => ({
    type: "url",
    url: resolveEnvVars(s.url),
    name: s.name
  }));
}

function resolveEnvVars(str) {
  return str.replace(/\$\{(\w+)\}/g, (_, key) => process.env[key] || "");
}
```

## Full Orchestration Flow

```javascript
async function orchestrate(conversationId, userMessage) {
  // 1. Classify intent (fast, cheap)
  const intents = await classifyIntent(userMessage);

  // 2. Select MCP servers
  const mcpServers = selectServers(intents);

  // 3. Select model based on complexity
  const model = selectModel(intents.includes("analysis") ? "reason" : "chat");

  // 4. Get conversation history
  const history = await conversationManager.getHistory(conversationId);

  // 5. Build system prompt with relevant skill context
  const systemPrompt = buildSystemPrompt(intents);

  // 6. Call Claude with only the needed servers
  const response = await callWithRetry({
    model,
    system: systemPrompt,
    messages: [...history, { role: "user", content: userMessage }],
    mcpServers: mcpServers.length > 0 ? mcpServers : undefined
  });

  // 7. Parse and store
  const parsed = parseClaudeResponse(response);
  await conversationManager.appendMessage(conversationId, "user", userMessage);
  await conversationManager.appendMessage(conversationId, "assistant", parsed.fullText);

  return parsed;
}
```

## Dynamic System Prompt Builder

Inject only the relevant skill context into the system prompt:

```javascript
function buildSystemPrompt(intents) {
  const basePrompt = `You are a helpful assistant with access to various tools.`;

  const skillContexts = {
    defect: "When working with Octane defects, always use sharedSpaceId: 1001 and workSpaceId: 1003.",
    feature: "Octane features use the same workspace config as defects.",
    calendar: "For calendar operations, confirm times and timezone with the user.",
    email: "When drafting emails, ask for confirmation before sending.",
  };

  const relevant = intents
    .filter(i => skillContexts[i])
    .map(i => skillContexts[i])
    .join("\n");

  return relevant ? `${basePrompt}\n\n${relevant}` : basePrompt;
}
```

## Multi-Server Response Handling

When multiple MCP servers are attached, the response may contain tool results
from different servers. Group and process them:

```javascript
function groupMCPResults(parsed) {
  const grouped = {};

  for (const toolUse of parsed.mcpToolUse) {
    // Tool names are prefixed with server name: "octane-mcp__get_defect"
    const [server, tool] = toolUse.name.split("__");
    if (!grouped[server]) grouped[server] = [];
    grouped[server].push({ tool, input: toolUse.input });
  }

  return grouped;
}
```

## Failure Isolation

If one MCP server fails, the others should still work:

```javascript
async function orchestrateWithIsolation(conversationId, userMessage) {
  const intents = await classifyIntent(userMessage);
  const mcpServers = selectServers(intents);

  try {
    // Try with all selected servers
    return await callWithRetry({
      messages: [{ role: "user", content: userMessage }],
      mcpServers
    });
  } catch (err) {
    if (mcpServers.length > 1) {
      // Retry with each server individually to find which failed
      for (const server of mcpServers) {
        try {
          await callWithRetry({
            messages: [{ role: "user", content: `Test connection to ${server.name}` }],
            mcpServers: [server]
          });
        } catch {
          console.warn(`MCP server ${server.name} is down, excluding`);
          mcpServers.splice(mcpServers.indexOf(server), 1);
        }
      }

      // Retry without the failed server(s)
      return await callWithRetry({
        messages: [{ role: "user", content: userMessage }],
        mcpServers
      });
    }
    throw err;
  }
}
```

## Performance Optimization

- **Cache intent classification** — If the conversation topic hasn't changed, reuse the last classification
- **Pre-warm connections** — Ping MCP servers at startup to catch failures early
- **Parallel tool calls** — Claude can call multiple tools in a single turn; let it
- **Token budgeting** — Each MCP server adds ~200-500 tokens of tool definitions; factor this into your context window budget
