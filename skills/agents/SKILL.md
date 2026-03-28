---
name: agents
description: >
  Multi-agent orchestration patterns for Claude-powered apps. Use this skill when
  building orchestrator-worker systems, spawning subagents, implementing agent teams,
  designing lead-agent coordination, parallel task execution, or any system where
  multiple Claude instances work together. Also trigger for task decomposition,
  agent-to-agent communication, debate patterns, and scaling agent architectures.
  Based on Anthropic's official building-effective-agents research and production patterns.
---

# Agents & Multi-Agent Orchestration Skill

From Anthropic's research: "Agents are just workflows with feedback loops.
The sophistication comes from how you architect those loops."

## Core Principle: Start Simple, Add Complexity Only When Proven

Anthropic's #1 recommendation: don't build a multi-agent system when a single
prompt works. Escalate only when you can measure the improvement.

```
Single Prompt → Prompt Chain → Router → Orchestrator-Workers → Agent Teams
     ↑                                                              ↑
 Start here                                          Only if you need it
```

## Pattern 1: Prompt Chaining (Simplest)

One Claude call feeds into the next, with deterministic gates between steps:

```javascript
async function promptChain(userInput) {
  // Step 1: Classify
  const intent = await callClaude({
    model: HAIKU,
    messages: [{ role: "user", content: `Classify: ${userInput}` }]
  });

  // Gate: validate classification
  if (!VALID_INTENTS.includes(intent)) throw new Error("Unknown intent");

  // Step 2: Process
  const result = await callClaude({
    model: SONNET,
    messages: [{ role: "user", content: `Process as ${intent}: ${userInput}` }]
  });

  // Step 3: Format
  return await callClaude({
    model: HAIKU,
    messages: [{ role: "user", content: `Format for display: ${result}` }]
  });
}
```

## Pattern 2: Router (Fan-Out)

Route to specialized handlers based on intent:

```javascript
const ROUTES = {
  defect:   { model: SONNET, mcpServers: ["octane"],   system: "You are a QA assistant..." },
  calendar: { model: HAIKU,  mcpServers: ["gcal"],     system: "You are a scheduling assistant..." },
  code:     { model: SONNET, mcpServers: [],            system: "You are a coding assistant..." },
  analysis: { model: OPUS,   mcpServers: [],            system: "You are a research analyst..." },
};

async function routeRequest(userMessage) {
  const intent = await classifyIntent(userMessage);
  const route = ROUTES[intent] || ROUTES.analysis;
  return callClaude({ ...route, messages: [{ role: "user", content: userMessage }] });
}
```

## Pattern 3: Orchestrator-Workers (Anthropic's Research Pattern)

A lead agent decomposes tasks and delegates to specialized workers:

```javascript
async function orchestratorWorker(task) {
  // Lead agent creates the plan
  const plan = await callClaude({
    model: OPUS,
    system: `You are a lead researcher. Decompose the task into 2-5 subtasks.
      Respond with JSON: { "subtasks": [{ "id": 1, "description": "...", "tools_needed": [...] }] }
      Each subtask should be independent and parallelizable.
      Include clear output format expectations for each worker.`,
    messages: [{ role: "user", content: task }]
  });

  const subtasks = JSON.parse(plan.content[0].text).subtasks;

  // Spawn workers in parallel
  const results = await Promise.allSettled(
    subtasks.map(subtask =>
      callClaude({
        model: SONNET,
        system: `You are a research worker. Complete this subtask thoroughly.
          Return structured results the lead agent can synthesize.`,
        messages: [{ role: "user", content: subtask.description }],
        mcpServers: selectServers(subtask.tools_needed)
      })
    )
  );

  // Lead agent synthesizes
  const synthesis = await callClaude({
    model: OPUS,
    system: "Synthesize these worker results into a comprehensive answer.",
    messages: [{
      role: "user",
      content: `Original task: ${task}\n\nWorker results:\n${
        results.map((r, i) => `Worker ${i+1}: ${r.value?.content[0]?.text || "FAILED"}`).join("\n\n")
      }`
    }]
  });

  return synthesis;
}
```

## Pattern 4: Agent Teams (Claude Code Native)

For Claude Code projects, agent teams let multiple sessions coordinate:

```
Lead Agent (Opus)
├── Frontend Agent (Sonnet) — owns src/components/
├── Backend Agent (Sonnet)  — owns src/api/
├── Test Agent (Sonnet)     — owns tests/
└── Security Agent (Opus)   — reviews all changes
```

Configuration in `.claude/agents/`:

```markdown
<!-- .claude/agents/backend-architect.md -->
You are a backend architecture specialist.

Your responsibilities:
- Design and implement API endpoints
- Manage database schemas and migrations
- Ensure error handling and validation
- You own: src/api/, src/services/, src/middleware/

Communication rules:
- Report progress to the lead agent after each major change
- If you need frontend types, request them from the frontend agent
- Never modify files outside your owned directories
```

## Key Lessons from Anthropic's Production Systems

### 1. Teach the orchestrator HOW to delegate
Don't just say "research X." Give specific objectives, output formats,
tool guidance, and clear task boundaries.

### 2. Scale effort to query complexity
Embed scaling rules: simple questions get 1 worker, complex research gets 5.

### 3. Use the model's intelligence for error recovery
Tell agents when tools fail and let them adapt — this works surprisingly well.

### 4. Production sweet spot
2-5 teammates, 5-6 tasks per teammate. Teams larger than 5 hit coordination
overhead. Tasks below 3 per agent don't justify spawn overhead.

### 5. Structured disagreement
The most underused pattern: spawn 2 agents with opposing hypotheses and have
them try to disprove each other. The surviving theory is much more likely correct.

## Anti-Patterns

- **Over-engineering**: Don't build multi-agent when a single prompt works
- **Vague delegation**: "Research X" fails; "Find the top 5 Y from Z source, return as JSON" works
- **Shared state mutation**: Agents should own distinct files/data; no concurrent writes
- **Ignoring failures**: Always handle worker failures; the lead must adapt
- **Anchoring bias**: Sequential investigation biases toward first findings; use parallel
