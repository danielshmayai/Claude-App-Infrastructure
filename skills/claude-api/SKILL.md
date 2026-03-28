---
name: claude-api
description: >
  Patterns and best practices for calling the Anthropic Claude API. Use this skill
  whenever building a backend that calls Claude, implementing streaming responses,
  handling tool use responses, managing conversation history, selecting the right model,
  or parsing structured output from Claude. Also trigger for error handling, retry logic,
  token management, and cost optimization with the Anthropic API.
---

# Claude API Integration Skill

Reference patterns for calling the Anthropic Messages API from your application backend.

## Core API Call Pattern

```javascript
async function callClaude({ messages, system, tools, mcpServers, model, stream }) {
  const body = {
    model: model || process.env.CLAUDE_MODEL_PRIMARY,
    max_tokens: parseInt(process.env.CLAUDE_MAX_TOKENS) || 4096,
    messages,
  };

  if (system) body.system = system;
  if (tools) body.tools = tools;
  if (mcpServers) body.mcp_servers = mcpServers;
  if (stream) body.stream = true;

  const response = await fetch("https://api.anthropic.com/v1/messages", {
    method: "POST",
    headers: {
      "Content-Type": "application/json",
      "x-api-key": process.env.ANTHROPIC_API_KEY,
      "anthropic-version": "2023-06-01"
    },
    body: JSON.stringify(body)
  });

  if (!response.ok) {
    const error = await response.json();
    throw new ClaudeAPIError(response.status, error);
  }

  return stream ? response.body : response.json();
}
```

## Streaming with SSE (Server-Sent Events)

For real-time response delivery to the frontend:

```javascript
// Backend: pipe Claude stream to client
app.get("/api/chat/stream", async (req, res) => {
  res.setHeader("Content-Type", "text/event-stream");
  res.setHeader("Cache-Control", "no-cache");
  res.setHeader("Connection", "keep-alive");

  const stream = await callClaude({
    messages: req.body.messages,
    stream: true
  });

  const reader = stream.getReader();
  const decoder = new TextDecoder();

  while (true) {
    const { done, value } = await reader.read();
    if (done) break;
    const chunk = decoder.decode(value);
    res.write(`data: ${chunk}\n\n`);
  }

  res.write("data: [DONE]\n\n");
  res.end();
});
```

## Parsing Tool Use & MCP Responses

Claude responses can contain mixed content blocks. Parse by type, not position:

```javascript
function parseClaudeResponse(data) {
  const result = {
    text: [],
    toolUse: [],
    toolResults: [],
    mcpToolUse: [],
    mcpToolResults: []
  };

  for (const block of data.content) {
    switch (block.type) {
      case "text":
        result.text.push(block.text);
        break;
      case "tool_use":
        result.toolUse.push({ id: block.id, name: block.name, input: block.input });
        break;
      case "tool_result":
        result.toolResults.push(block);
        break;
      case "mcp_tool_use":
        result.mcpToolUse.push({ name: block.name, input: block.input });
        break;
      case "mcp_tool_result":
        result.mcpToolResults.push(block);
        break;
    }
  }

  result.fullText = result.text.join("\n");
  return result;
}
```

## Structured Output (JSON from Claude)

When you need Claude to return structured data for your UI:

```javascript
const response = await callClaude({
  messages: [{ role: "user", content: userQuery }],
  system: `You are a data extraction assistant. 
    Respond ONLY with valid JSON, no markdown fences, no preamble.
    Schema: { "items": [{ "title": string, "priority": "high"|"medium"|"low" }] }`
});

// Parse safely
const text = response.content.find(b => b.type === "text")?.text || "{}";
const clean = text.replace(/```json|```/g, "").trim();
const data = JSON.parse(clean);
```

## Conversation History Management

Claude is stateless. Your backend manages the conversation:

```javascript
class ConversationManager {
  constructor(db) { this.db = db; }

  async getHistory(conversationId, tokenBudget = 100000) {
    const messages = await this.db.query(
      "SELECT role, content FROM messages WHERE conversation_id = $1 ORDER BY created_at",
      [conversationId]
    );

    // Trim from the beginning if over budget, always keep the last message
    return this.trimToTokenBudget(messages, tokenBudget);
  }

  async appendMessage(conversationId, role, content) {
    await this.db.query(
      "INSERT INTO messages (conversation_id, role, content) VALUES ($1, $2, $3)",
      [conversationId, role, content]
    );
  }

  trimToTokenBudget(messages, budget) {
    // Rough estimate: 1 token ≈ 4 chars
    let totalChars = messages.reduce((sum, m) =>
      sum + JSON.stringify(m.content).length, 0);

    while (totalChars > budget * 4 && messages.length > 1) {
      const removed = messages.shift();
      totalChars -= JSON.stringify(removed.content).length;
    }
    return messages;
  }
}
```

## Model Selection Helper

```javascript
function selectModel(intent) {
  const routing = {
    classify:    process.env.CLAUDE_MODEL_FAST,     // haiku — fast, cheap
    route:       process.env.CLAUDE_MODEL_FAST,     // haiku
    code:        process.env.CLAUDE_MODEL_PRIMARY,  // sonnet — strong coding
    analyze:     process.env.CLAUDE_MODEL_PRIMARY,  // sonnet
    reason:      process.env.CLAUDE_MODEL_ADVANCED, // opus — complex reasoning
    create:      process.env.CLAUDE_MODEL_ADVANCED, // opus — creative/nuanced
    summarize:   process.env.CLAUDE_MODEL_PRIMARY,  // sonnet
    chat:        process.env.CLAUDE_MODEL_FAST,     // haiku — quick responses
  };
  return routing[intent] || process.env.CLAUDE_MODEL_PRIMARY;
}
```

## Error Handling

```javascript
class ClaudeAPIError extends Error {
  constructor(status, body) {
    super(`Claude API ${status}: ${body?.error?.message || "Unknown"}`);
    this.status = status;
    this.body = body;
    this.retryable = [429, 500, 502, 503, 529].includes(status);
    this.retryAfter = status === 429
      ? parseInt(body?.error?.retry_after || "5")
      : null;
  }
}

async function callWithRetry(params, maxRetries = 3) {
  for (let attempt = 0; attempt <= maxRetries; attempt++) {
    try {
      return await callClaude(params);
    } catch (err) {
      if (!err.retryable || attempt === maxRetries) throw err;

      const delay = err.retryAfter
        ? err.retryAfter * 1000
        : Math.pow(2, attempt) * 1000;

      console.log(`Retry ${attempt + 1}/${maxRetries} in ${delay}ms`);
      await new Promise(r => setTimeout(r, delay));
    }
  }
}
```

## Sending Files to Claude

```javascript
// PDF
async function sendPDF(pdfBuffer, question) {
  const base64 = pdfBuffer.toString("base64");
  return callClaude({
    messages: [{
      role: "user",
      content: [
        { type: "document", source: { type: "base64", media_type: "application/pdf", data: base64 }},
        { type: "text", text: question }
      ]
    }]
  });
}

// Image
async function sendImage(imageBuffer, mediaType, question) {
  const base64 = imageBuffer.toString("base64");
  return callClaude({
    messages: [{
      role: "user",
      content: [
        { type: "image", source: { type: "base64", media_type: mediaType, data: base64 }},
        { type: "text", text: question }
      ]
    }]
  });
}
```
