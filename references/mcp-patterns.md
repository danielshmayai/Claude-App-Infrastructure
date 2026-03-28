# MCP Integration Patterns

Deep-dive reference for MCP (Model Context Protocol) integration patterns
used across the Claude App Infrastructure.

## Pattern 1: Single Server, Direct Attach

The simplest pattern. One MCP server, attached to every request.

```javascript
// Good for: prototyping, single-purpose apps
const response = await callClaude({
  messages,
  mcpServers: [{
    type: "url",
    url: "http://localhost:8080/mcp",
    name: "my-server"
  }]
});
```

**When to use:** Your app only talks to one external system (e.g., only Octane).

## Pattern 2: Intent-Based Routing

Classify intent first, attach only needed servers.
See `skills/mcp-orchestrator/SKILL.md` for full implementation.

**When to use:** Your app connects to 2+ MCP servers and you want to
minimize latency and token usage.

## Pattern 3: Cascading Tool Use

Claude calls a tool, gets a result, then calls another tool based on that result.
This happens automatically within a single API call when multiple servers are attached.

```
User: "Find defect 2045 and schedule a meeting to discuss it"
  → Claude calls octane-mcp__get_defect(2045)
  → Gets defect details
  → Claude calls google-calendar__create_event(...)
  → Returns combined result
```

**When to use:** Cross-system workflows where the output of one tool feeds into another.

## Pattern 4: Parallel Tool Execution

Claude can call multiple tools simultaneously in a single turn:

```
User: "Get my work items and check my calendar for tomorrow"
  → Claude calls octane-mcp__fetch_My_Work_Items AND google-calendar__list_events
  → Both execute in parallel
  → Claude synthesizes results
```

**When to use:** Independent data fetches that don't depend on each other.

## Pattern 5: Custom MCP Server

Build your own MCP server to expose application-specific tools:

```javascript
// Minimal MCP server using the MCP SDK
import { Server } from "@modelcontextprotocol/sdk/server/index.js";
import { StdioServerTransport } from "@modelcontextprotocol/sdk/server/stdio.js";

const server = new Server({ name: "my-custom-mcp", version: "1.0.0" }, {
  capabilities: { tools: {} }
});

server.setRequestHandler("tools/list", async () => ({
  tools: [{
    name: "search_knowledge_base",
    description: "Search the internal knowledge base",
    inputSchema: {
      type: "object",
      properties: {
        query: { type: "string", description: "Search query" }
      },
      required: ["query"]
    }
  }]
}));

server.setRequestHandler("tools/call", async (request) => {
  if (request.params.name === "search_knowledge_base") {
    const results = await myDB.search(request.params.arguments.query);
    return { content: [{ type: "text", text: JSON.stringify(results) }] };
  }
});

const transport = new StdioServerTransport();
await server.connect(transport);
```

## Anti-Patterns to Avoid

1. **Attaching all servers always** — Wastes tokens on tool definitions you won't use
2. **No error handling on MCP calls** — Servers go down; always have fallbacks
3. **Hardcoding workspace/space IDs** — Put them in config, not in code
4. **Ignoring tool result types** — Parse by `block.type`, not array position
5. **Synchronous MCP health checks** — Do them async at startup, not per-request
