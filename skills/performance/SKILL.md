---
name: performance
description: >
  Performance optimization for Claude-powered apps. Use this skill when optimizing
  response latency, implementing streaming, parallel API calls, connection pooling,
  MCP server performance, caching layers, or diagnosing slow response times. Also
  trigger for load testing, benchmarking, and production performance monitoring.
---

# Performance Skill

Users expect sub-second first-token latency. This skill covers all strategies
for making Claude-powered apps fast.

## Latency Breakdown

```
User request → Your server (5ms)
  → Intent classification via Haiku (200ms)
  → MCP server selection (1ms)
  → Claude API call (1-15s depending on model/complexity)
    → MCP tool calls within the API call (100-5000ms per tool)
  → Response post-processing (5ms)
  → Stream to client (progressive)
```

## 1. Streaming (Critical for UX)

Stream tokens to the user as Claude generates them:

```javascript
// Backend: SSE streaming
app.post("/api/chat", async (req, res) => {
  res.writeHead(200, {
    "Content-Type": "text/event-stream",
    "Cache-Control": "no-cache",
    "Connection": "keep-alive",
    "X-Accel-Buffering": "no"  // Disable nginx buffering
  });

  const response = await fetch("https://api.anthropic.com/v1/messages", {
    method: "POST",
    headers: {
      "Content-Type": "application/json",
      "x-api-key": process.env.ANTHROPIC_API_KEY,
      "anthropic-version": "2023-06-01"
    },
    body: JSON.stringify({
      ...req.body,
      stream: true
    })
  });

  const reader = response.body.getReader();
  const decoder = new TextDecoder();

  try {
    while (true) {
      const { done, value } = await reader.read();
      if (done) break;
      const chunk = decoder.decode(value, { stream: true });
      res.write(chunk);
    }
  } finally {
    res.write("data: [DONE]\n\n");
    res.end();
  }
});
```

## 2. Parallel Processing

Run independent operations concurrently:

```javascript
async function parallelProcessing(userMessage, conversationId) {
  // These don't depend on each other — run in parallel
  const [intent, history, userMemory] = await Promise.all([
    classifyIntent(userMessage),                    // 200ms
    conversationManager.getHistory(conversationId), // 50ms
    memoryManager.getRelevant(userId, userMessage),  // 100ms
  ]);

  // Now use all results together
  return callClaude({
    model: selectModel(intent),
    system: buildSystemPrompt(intent, userMemory),
    messages: [...history, { role: "user", content: userMessage }],
    mcpServers: selectServers(intent),
    stream: true
  });
}
```

## 3. Connection Pooling

Keep MCP and database connections warm:

```javascript
import { Pool } from "pg";

const dbPool = new Pool({
  connectionString: process.env.DATABASE_URL,
  min: 5,           // Keep 5 connections warm
  max: 20,          // Max 20 concurrent
  idleTimeoutMillis: 30000,
  connectionTimeoutMillis: 5000,
});

// MCP connection pre-warming
async function warmMCPConnections() {
  const registry = loadRegistry();
  for (const server of registry.servers) {
    try {
      await fetch(server.url, { method: "HEAD", signal: AbortSignal.timeout(3000) });
      console.log(`MCP ${server.name}: warm`);
    } catch {
      console.warn(`MCP ${server.name}: cold or unreachable`);
    }
  }
}

// Run at startup
warmMCPConnections();
// Re-warm periodically
setInterval(warmMCPConnections, 60000);
```

## 4. Model Selection for Speed

| Scenario               | Model   | Typical Latency | Why                      |
|------------------------|---------|-----------------|--------------------------|
| Intent classification  | Haiku   | 100-300ms       | Simple task, fast model  |
| Quick Q&A              | Haiku   | 200-500ms       | Short response needed    |
| Standard work          | Sonnet  | 500ms-3s        | Good quality/speed       |
| Complex reasoning      | Opus    | 2-15s           | Quality matters more     |
| Streaming first token  | Sonnet  | 300-600ms       | Fast TTFT               |

## 5. Caching Layers

```
Request → L1: In-memory cache (1ms)
  miss → L2: Redis cache (5ms)
    miss → L3: Prompt cache (Anthropic) (saves input tokens)
      miss → L4: Full API call (1-15s)
```

## 6. Load Testing

```javascript
// load-test.js using autocannon
import autocannon from "autocannon";

const result = await autocannon({
  url: "http://localhost:3000/api/chat",
  method: "POST",
  headers: { "Content-Type": "application/json" },
  body: JSON.stringify({
    message: "What is the status of defect 2045?",
    conversationId: "test"
  }),
  connections: 10,    // Concurrent users
  duration: 30,       // 30 seconds
  pipelining: 1,
});

console.table({
  "Avg Latency": `${result.latency.average}ms`,
  "P99 Latency": `${result.latency.p99}ms`,
  "Requests/sec": result.requests.average,
  "Errors": result.errors,
});
```

## Performance Budget

| Metric              | Target    | Alert At  |
|----------------------|-----------|-----------|
| Time to first token  | < 800ms   | > 2s      |
| Full response (simple) | < 2s   | > 5s      |
| Full response (complex) | < 10s | > 20s     |
| MCP tool call        | < 1s      | > 3s      |
| P99 latency          | < 5s      | > 15s     |
| Error rate            | < 1%     | > 5%      |
