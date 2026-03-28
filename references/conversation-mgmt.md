# Conversation Management Strategies

Claude is stateless between API calls. Your application is responsible for
managing conversation history, context injection, and token budgeting.

## Database Schema

```sql
CREATE TABLE conversations (
  id            UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  user_id       UUID NOT NULL,
  title         TEXT,
  created_at    TIMESTAMPTZ DEFAULT NOW(),
  updated_at    TIMESTAMPTZ DEFAULT NOW()
);

CREATE TABLE messages (
  id              UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  conversation_id UUID REFERENCES conversations(id) ON DELETE CASCADE,
  role            TEXT NOT NULL CHECK (role IN ('user', 'assistant', 'system')),
  content         JSONB NOT NULL,
  token_count     INTEGER,
  created_at      TIMESTAMPTZ DEFAULT NOW()
);

CREATE TABLE file_refs (
  id              UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  conversation_id UUID REFERENCES conversations(id) ON DELETE CASCADE,
  filename        TEXT NOT NULL,
  content_block   JSONB NOT NULL,
  used            BOOLEAN DEFAULT FALSE,
  created_at      TIMESTAMPTZ DEFAULT NOW()
);

CREATE INDEX idx_messages_conversation ON messages(conversation_id, created_at);
```

## Token Budget Allocation

For a 200K context window, allocate roughly:

| Component              | Token Budget | Notes                           |
|------------------------|--------------|---------------------------------|
| System prompt          | ~2,000       | Base instructions               |
| Active skill context   | ~1,500       | Injected skill SKILL.md content |
| MCP tool definitions   | ~500/server  | Auto-generated from server      |
| Conversation history   | ~180,000     | Rolling window                  |
| Response headroom      | ~4,096       | max_tokens setting              |

## Context Window Strategies

### Strategy 1: Rolling Window (Default)
Keep the N most recent messages. Simple, works for most cases.

### Strategy 2: Summary + Recent
Periodically summarize older messages into a condensed block.
Keep the summary + last N messages. Better for long conversations.

### Strategy 3: RAG-Augmented
Embed all messages into a vector DB. For each new message, retrieve
the most relevant past messages. Best for topic-jumping conversations.

## Session State Injection

For stateful apps (dashboards, multi-step workflows), serialize app state
into the system prompt:

```javascript
function buildSystemPromptWithState(skills, appState) {
  return `You are an assistant for ${appState.appName}.

Current context:
- User: ${appState.userName} (${appState.userRole})
- Active project: ${appState.projectName}
- Current view: ${appState.currentPage}
- Pending actions: ${JSON.stringify(appState.pendingActions)}

${skills.map(s => s.context).join("\n")}`;
}
```
