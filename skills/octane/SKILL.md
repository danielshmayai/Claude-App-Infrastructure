---
name: octane
description: >
  ALM Octane (OpenText) integration skill for defect tracking, feature management,
  and work item operations via MCP. Use this skill whenever the user mentions defects,
  features, stories, work items, Octane, ALM, QA tracking, or needs to interact with
  their project management system. Also trigger when posting comments to defects,
  fetching work items, or querying Octane entities.
---

# ALM Octane Integration Skill

Manages all interactions with ALM Octane via the `octane-java-remote-mcp` MCP server.

## Critical Configuration

These values are non-negotiable — using wrong IDs causes silent failures that look
like connectivity errors:

```
sharedSpaceId: 1001       ← Always this value
workSpaceId:   1003       ← NOT 1002 (1002 returns workspace accessibility error)
```

Read these from environment config, never hardcode in application logic.

## Available Tools

| Tool                   | Required Parameters                                              | Notes                              |
|------------------------|------------------------------------------------------------------|------------------------------------|
| `get_defect`           | `entityId`, `workSpaceId`, `sharedSpaceId`                       | Returns full defect details        |
| `get_feature`          | `entityId`, `workSpaceId`, `sharedSpaceId`                       | Returns feature details            |
| `get_story`            | `entityId`, `workSpaceId`, `sharedSpaceId`                       | Returns user story details         |
| `create_comment`       | `text`, `entityId`, `entityType`, `workSpaceId`, `sharedSpaceId` | HTML formatting supported in text  |
| `fetch_My_Work_Items`  | `workSpaceId`, `sharedSpaceId`                                   | Can be slow; retry on empty result |

**Important:** There is NO `get_quality_story` tool. Only `get_defect`, `get_feature`, `get_story`.

## Tool Parameter Gotchas

### create_comment
The text field is called `text`, NOT `comment`. This is a common mistake:

```javascript
// WRONG
{ comment: "Fixed in build 42", entityId: "1234", entityType: "defect", ... }

// CORRECT
{ text: "Fixed in build 42", entityId: "1234", entityType: "defect", ... }
```

The `entityType` must be the string `"defect"` (not `"defects"` or `"Defect"`).

HTML is supported in the `text` field:
```javascript
{ text: "<b>Status Update:</b> Verified fix in build <code>42.1.3</code>", ... }
```

### fetch_My_Work_Items
This endpoint is intermittently slow. If it returns an empty result, retry the
exact same call without changing parameters — the issue is server-side latency,
not a parameter problem.

### Entity IDs
Defect IDs are NOT necessarily sequential. Always fetch and verify rather than
assuming ID ranges.

## MCP Server Connection

The Octane MCP server (`octane-java-remote-mcp`) must be running before Claude
Desktop or your application connects to it. If you see "Could not attach to MCP
server" errors:

1. Verify the MCP server process is running
2. Restart Claude Desktop (or your app's MCP client) AFTER the server is confirmed up
3. Check the server URL matches your config (default: `http://localhost:8080/mcp`)

## Usage Pattern in API Calls

When calling the Anthropic API with Octane MCP attached:

```javascript
const response = await fetch("https://api.anthropic.com/v1/messages", {
  method: "POST",
  headers: { "Content-Type": "application/json" },
  body: JSON.stringify({
    model: "claude-sonnet-4-20250514",
    max_tokens: 1000,
    messages: [{ role: "user", content: "Get details for defect 2045" }],
    mcp_servers: [{
      type: "url",
      url: process.env.MCP_OCTANE_URL,
      name: "octane-mcp"
    }]
  })
});
```

## Error Handling

| Error Pattern                        | Likely Cause              | Fix                            |
|--------------------------------------|---------------------------|--------------------------------|
| "workspace accessibility error"      | Wrong workSpaceId (1002)  | Use workSpaceId: 1003          |
| "Could not attach to MCP server"     | Server not running        | Start server, restart client   |
| Empty result from fetch_My_Work_Items| Server latency            | Retry same call                |
| "entity not found"                   | Wrong entityId            | Verify ID exists in Octane     |
