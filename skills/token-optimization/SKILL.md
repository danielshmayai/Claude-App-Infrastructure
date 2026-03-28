---
name: token-optimization
description: >
  Token consumption optimization for Claude-powered apps. Use this skill when reducing
  API costs, implementing code-execution-with-MCP patterns, progressive tool discovery,
  context window management, smart compaction, caching strategies, or any optimization
  that reduces token usage. Based on Anthropic's engineering finding that code execution
  with MCP reduced token usage by 98.7% (from 150K to 2K tokens).
---

# Token Optimization Skill

Anthropic's engineering team found that a workflow consuming 150,000 tokens via direct
tool calls used only 2,000 tokens with code execution + filesystem-based MCP. That's
a 98.7% reduction.

## The Core Problem

Direct MCP tool calls have two token sinks:

1. **Tool definitions loaded upfront** — Every connected MCP server dumps all tool
   schemas into context, even if you only use 1 of 50 tools
2. **Intermediate results flow through the model** — A 50K-token document gets
   passed through context just to extract one field

## Solution: Code Execution with MCP (Anthropic's Recommended Pattern)

Instead of making Claude call tools directly, have Claude write code that calls tools:

### Before (Direct Tool Calls — 150K tokens)
```
Claude context loads: 50 tool definitions (10K tokens)
Claude calls: get_document → result (50K tokens) flows through context
Claude calls: update_record with data from document → result flows through context
Total: ~150K tokens
```

### After (Code Execution — 2K tokens)
```
Claude writes code that:
  1. Reads only the tool definition it needs from filesystem
  2. Calls get_document
  3. Extracts the needed field IN CODE (not in Claude's context)
  4. Calls update_record with just the extracted field
Total: ~2K tokens
```

## Progressive Tool Discovery

Don't load all tool definitions upfront. Present them as a filesystem:

```
servers/
├── octane/
│   ├── get_defect.ts      — tool definition + types
│   ├── get_feature.ts
│   ├── create_comment.ts
│   └── fetch_work_items.ts
├── google-calendar/
│   ├── list_events.ts
│   └── create_event.ts
└── gmail/
    ├── search_messages.ts
    └── create_draft.ts
```

The agent explores the filesystem, reads only the tool definitions it needs,
and loads them on demand. This shifts the tool catalog from context to code.

## Implementation: Search-Based Tool Discovery

Add a `search_tools` meta-tool that lets Claude find relevant tools without
loading all definitions:

```javascript
const searchTools = {
  name: "search_tools",
  description: "Search available tools by keyword. Returns matching tool names and descriptions.",
  inputSchema: {
    type: "object",
    properties: {
      query: { type: "string", description: "Search keyword" }
    }
  }
};

async function handleSearchTools(query) {
  const allTools = loadToolIndex(); // lightweight name+description only
  return allTools
    .filter(t => t.name.includes(query) || t.description.includes(query))
    .map(t => ({ name: t.name, description: t.description }))
    .slice(0, 5);
}
```

## Context Window Budget Calculator

```javascript
function calculateTokenBudget(config) {
  const CONTEXT_WINDOW = 200000;

  const budget = {
    system_prompt:      2000,
    active_skills:      config.skillCount * 500,
    mcp_tool_defs:      config.mcpServerCount * 300,  // With progressive discovery
    response_headroom:  config.maxTokens || 4096,
    safety_margin:      2000,
  };

  const used = Object.values(budget).reduce((a, b) => a + b, 0);
  budget.conversation_history = CONTEXT_WINDOW - used;

  return budget;
}

// Example: 3 skills, 2 MCP servers
// { system: 2K, skills: 1.5K, mcp: 600, response: 4K, safety: 2K }
// → 189,900 tokens available for conversation history
```

## Caching Strategies

### 1. Prompt Caching (Anthropic Native)
Cache the system prompt and tool definitions across requests. Anthropic's API
supports prompt caching — identical prefixes are cached and don't count as
new input tokens on subsequent calls.

### 2. Response Caching (Application Level)
```javascript
const responseCache = new Map();

async function cachedCall(params) {
  const key = JSON.stringify({
    model: params.model,
    messages: params.messages.slice(-1), // Only cache on last message
    tools: params.tools?.map(t => t.name)
  });

  if (responseCache.has(key)) {
    const cached = responseCache.get(key);
    if (Date.now() - cached.timestamp < 300000) { // 5 min TTL
      return cached.response;
    }
  }

  const response = await callClaude(params);
  responseCache.set(key, { response, timestamp: Date.now() });
  return response;
}
```

### 3. Semantic Caching (Advanced)
Embed queries, find similar past queries, return cached responses for near-matches.

## Smart Compaction

When conversation history exceeds budget, compact intelligently:

```javascript
async function smartCompact(messages, budget) {
  // Keep: system prompt, last 5 messages, any messages with tool results
  const protected_msgs = [
    ...messages.slice(0, 1),        // system
    ...messages.slice(-5),          // recent
    ...messages.filter(m => m.content?.some?.(c => c.type === "tool_result"))
  ];

  // Summarize the rest
  const toSummarize = messages.filter(m => !protected_msgs.includes(m));

  const summary = await callClaude({
    model: HAIKU, // cheap summarization
    messages: [{
      role: "user",
      content: `Summarize this conversation, preserving: key decisions, 
        file paths mentioned, error messages, and action items.\n\n${
        toSummarize.map(m => `${m.role}: ${JSON.stringify(m.content)}`).join("\n")
      }`
    }]
  });

  return [
    messages[0], // system
    { role: "assistant", content: `[Conversation summary: ${summary.content[0].text}]` },
    ...messages.slice(-5)
  ];
}
```

## Cost Monitoring

Track and optimize spend per conversation:

```javascript
function estimateCost(usage, model) {
  const rates = {
    "claude-haiku-4-5":   { input: 0.80, output: 4.00 },   // per 1M tokens
    "claude-sonnet-4":    { input: 3.00, output: 15.00 },
    "claude-opus-4-6":    { input: 15.00, output: 75.00 },
  };

  const rate = rates[model] || rates["claude-sonnet-4"];
  return {
    input_cost:  (usage.input_tokens / 1_000_000) * rate.input,
    output_cost: (usage.output_tokens / 1_000_000) * rate.output,
    total:       ((usage.input_tokens / 1_000_000) * rate.input) +
                 ((usage.output_tokens / 1_000_000) * rate.output)
  };
}
```
