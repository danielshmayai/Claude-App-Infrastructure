---
name: memory-context
description: >
  Memory and context management for Claude-powered apps. Use this skill when implementing
  conversation persistence, context window strategies, CLAUDE.md hierarchies, compaction
  policies, RAG pipelines, state injection, or any system that manages what Claude
  remembers across sessions. Also trigger for vector database integration, embedding-based
  retrieval, and long-term knowledge management.
---

# Memory & Context Management Skill

Claude is stateless between API calls. Everything Claude "knows" must be in the
context window at call time. This skill covers all strategies for managing what's
in that window and how to persist knowledge across sessions.

## CLAUDE.md Hierarchy (Claude Code Pattern)

CLAUDE.md files load in layers — global preferences cascade into project-specific rules:

```
~/.claude/CLAUDE.md              ← Global (all projects)
├── ~/project/CLAUDE.md          ← Project root (all sessions in this project)
│   ├── ~/project/src/CLAUDE.md  ← Subdirectory (loaded when accessing src/)
│   └── ~/project/.claude/rules/*.md  ← Conditional rules (path-matched)
```

### CLAUDE.md Template

```markdown
# Project: My Claude App

## Architecture
- Backend: Node.js + Express
- Frontend: React + Vite + Tailwind
- Database: PostgreSQL with Drizzle ORM
- MCP: Octane (workSpaceId: 1003, sharedSpaceId: 1001)

## Key Commands
- `npm run dev` — Start dev server
- `npm run test` — Run test suite
- `npm run lint` — Run ESLint + Prettier

## Coding Standards
- TypeScript strict mode
- All API endpoints return { data, error } shape
- Use Zod for runtime validation
- Error messages must be user-friendly

## When Compacting
Preserve: list of modified files, current test status, active defect IDs,
and any MCP tool parameter discoveries.
```

## Context Window Strategies

### Strategy 1: Rolling Window (Simple)
Keep the most recent N messages. Oldest messages get dropped.
- **Pros**: Simple, predictable
- **Cons**: Loses early context that may be important

### Strategy 2: Summary + Recent (Recommended)
Periodically summarize older messages, keep summary + recent:

```javascript
class SummaryContextManager {
  constructor(maxMessages = 50, summaryThreshold = 30) {
    this.maxMessages = maxMessages;
    this.summaryThreshold = summaryThreshold;
  }

  async manage(messages) {
    if (messages.length <= this.maxMessages) return messages;

    const toSummarize = messages.slice(1, -this.summaryThreshold);
    const toKeep = messages.slice(-this.summaryThreshold);

    const summary = await callClaude({
      model: HAIKU,
      messages: [{
        role: "user",
        content: `Summarize this conversation concisely. Preserve:
          - Key decisions made
          - File paths and code changes discussed
          - Error messages encountered
          - Action items and their status
          - Any MCP tool parameters that were discovered
          
          Conversation:\n${toSummarize.map(m => `${m.role}: ${m.content}`).join("\n")}`
      }]
    });

    return [
      messages[0],  // system prompt
      { role: "assistant", content: `[Previous context summary]\n${summary.content[0].text}` },
      ...toKeep
    ];
  }
}
```

### Strategy 3: RAG-Augmented (Advanced)

Embed all messages into a vector database. For each new query, retrieve
the most relevant past messages:

```javascript
class RAGContextManager {
  constructor(vectorDB, embedModel) {
    this.db = vectorDB;
    this.embed = embedModel;
  }

  async store(conversationId, message) {
    const embedding = await this.embed(message.content);
    await this.db.upsert({
      id: `${conversationId}:${Date.now()}`,
      values: embedding,
      metadata: { role: message.role, content: message.content, conversationId }
    });
  }

  async retrieve(conversationId, query, topK = 10) {
    const queryEmbedding = await this.embed(query);
    const results = await this.db.query({
      vector: queryEmbedding,
      topK,
      filter: { conversationId }
    });
    return results.matches.map(m => ({
      role: m.metadata.role,
      content: m.metadata.content
    }));
  }

  async buildContext(conversationId, currentMessage, recentMessages) {
    const relevant = await this.retrieve(conversationId, currentMessage, 10);
    const deduplicated = relevant.filter(r =>
      !recentMessages.some(m => m.content === r.content)
    );

    return [
      { role: "system", content: "[Relevant past context]" },
      ...deduplicated.slice(0, 5),
      { role: "system", content: "[Recent conversation]" },
      ...recentMessages
    ];
  }
}
```

## State Injection Pattern

For stateful apps, serialize current state into the system prompt:

```javascript
function buildContextualSystem(baseSystem, appState, activeSkills) {
  const parts = [baseSystem];

  // Inject app state
  if (appState) {
    parts.push(`\n## Current State\n${JSON.stringify(appState, null, 2)}`);
  }

  // Inject active skill context
  for (const skill of activeSkills) {
    parts.push(`\n## ${skill.name} Context\n${skill.context}`);
  }

  return parts.join("\n");
}
```

## Cross-Session Memory

For knowledge that persists across conversations:

```sql
CREATE TABLE user_memory (
  id          UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  user_id     UUID NOT NULL,
  key         TEXT NOT NULL,
  value       JSONB NOT NULL,
  source      TEXT,                    -- which conversation created this
  confidence  FLOAT DEFAULT 1.0,      -- how reliable is this memory
  created_at  TIMESTAMPTZ DEFAULT NOW(),
  updated_at  TIMESTAMPTZ DEFAULT NOW(),
  expires_at  TIMESTAMPTZ,            -- optional TTL
  UNIQUE(user_id, key)
);

-- Example entries:
-- { key: "preferred_model", value: "opus", confidence: 0.9 }
-- { key: "octane_workspace_id", value: "1003", confidence: 1.0 }
-- { key: "timezone", value: "Asia/Jerusalem", confidence: 0.8 }
```

## Compaction Best Practices

- Run `/compact` manually at ~50% context usage (don't wait for auto)
- Use `/clear` when switching to a completely different task
- Tell Claude what to preserve: "focus on the API changes and modified files list"
- Add standing compaction instructions to CLAUDE.md
