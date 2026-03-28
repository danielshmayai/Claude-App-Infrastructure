---
name: self-improvement
description: >
  Self-learning and continuous improvement patterns for Claude-powered apps. Use this
  skill when implementing feedback loops, prompt optimization, automated skill refinement,
  user satisfaction tracking, A/B testing prompts, building evaluation pipelines that
  improve over time, or any system that learns from its own outputs. Also trigger for
  meta-agents that build agents, skill creation automation, and the Research → Plan →
  Execute → Review → Ship workflow.
---

# Self-Improvement & Continuous Learning Skill

The best Claude apps get better over time through structured feedback loops.
This isn't "self-learning AI" — it's engineering discipline applied to prompt
and skill optimization.

## The Improvement Loop

```
Observe → Measure → Hypothesize → Test → Deploy → Repeat

┌─────────────────────────────────────────────────┐
│                 Production                       │
│  User queries → Claude responds → User feedback  │
└─────────────┬───────────────────────┬───────────┘
              │                       │
         ┌────▼────┐           ┌──────▼──────┐
         │ Metrics │           │ Feedback DB │
         │ Store   │           │ (thumbs,    │
         │         │           │  corrections│
         └────┬────┘           │  escalations│
              │                └──────┬──────┘
         ┌────▼──────────────────────▼────┐
         │       Analysis Pipeline         │
         │  - Failure pattern detection    │
         │  - Low-confidence clustering    │
         │  - Cost anomaly detection       │
         └────────────┬───────────────────┘
                      │
         ┌────────────▼───────────────────┐
         │       Optimization              │
         │  - Prompt refinement            │
         │  - Skill updates                │
         │  - Model routing adjustments    │
         │  - New eval cases from failures │
         └────────────┬───────────────────┘
                      │
         ┌────────────▼───────────────────┐
         │       Eval & Deploy             │
         │  - Run evals on new prompts     │
         │  - A/B test in staging          │
         │  - Deploy if pass rate improves │
         └────────────────────────────────┘
```

## 1. Feedback Collection

```javascript
// Collect explicit and implicit signals
app.post("/api/feedback", async (req, res) => {
  const { conversationId, messageId, type, detail } = req.body;

  await db.query(`
    INSERT INTO feedback (conversation_id, message_id, type, detail, created_at)
    VALUES ($1, $2, $3, $4, NOW())
  `, [conversationId, messageId, type, detail]);

  res.json({ status: "recorded" });
});

// Implicit signals
const implicitSignals = {
  regenerated:     -0.5,   // User asked to regenerate (dissatisfied)
  edited:          -0.3,   // User edited the response
  copied:          +0.3,   // User copied the response (useful)
  followUp:        +0.1,   // User continued the conversation (engaged)
  abandoned:       -0.2,   // User left without follow-up
  thumbsUp:        +1.0,
  thumbsDown:      -1.0,
};
```

## 2. Failure Pattern Detection

```javascript
async function analyzeFailures(timeRange = "7d") {
  const failures = await db.query(`
    SELECT m.content, m.model, m.system_prompt, f.type, f.detail
    FROM feedback f
    JOIN messages m ON m.id = f.message_id
    WHERE f.type IN ('thumbs_down', 'regenerated')
    AND f.created_at > NOW() - INTERVAL '${timeRange}'
    ORDER BY f.created_at DESC
    LIMIT 100
  `);

  // Use Claude to analyze patterns
  const analysis = await callClaude({
    model: SONNET,
    system: `Analyze these failure cases and identify patterns.
      Group failures by root cause. For each group, suggest:
      1. A specific prompt change that would fix it
      2. A new eval case to prevent regression
      Return as JSON.`,
    messages: [{
      role: "user",
      content: JSON.stringify(failures.rows)
    }]
  });

  return JSON.parse(analysis.content[0].text);
}
```

## 3. Automated Prompt Optimization

```javascript
async function optimizePrompt(currentPrompt, evalCases, failureAnalysis) {
  // Generate candidate improvements
  const candidates = await callClaude({
    model: OPUS,
    system: `You are a prompt engineer. Given the current system prompt,
      evaluation results, and failure analysis, generate 3 improved versions.
      Each version should address specific failure patterns.
      Return as JSON array of { version: number, prompt: string, targets: string[] }.`,
    messages: [{
      role: "user",
      content: `Current prompt:\n${currentPrompt}\n\nFailures:\n${JSON.stringify(failureAnalysis)}`
    }]
  });

  const versions = JSON.parse(candidates.content[0].text);

  // Evaluate each candidate
  const results = await Promise.all(
    versions.map(async v => ({
      version: v.version,
      prompt: v.prompt,
      passRate: await runEvals(v.prompt, evalCases)
    }))
  );

  // Also eval the current prompt as baseline
  const baseline = await runEvals(currentPrompt, evalCases);

  // Return best performer
  const best = results.reduce((a, b) => a.passRate > b.passRate ? a : b);
  return {
    improved: best.passRate > baseline,
    currentPassRate: baseline,
    bestPassRate: best.passRate,
    bestPrompt: best.prompt,
    allResults: results
  };
}
```

## 4. Skill Auto-Refinement

When a skill consistently causes failures, auto-refine it:

```javascript
async function refineSkill(skillPath, failures) {
  const currentSkill = await fs.readFile(skillPath, "utf-8");

  const refinement = await callClaude({
    model: OPUS,
    system: `You are a skill author. Given a Claude skill (SKILL.md) and
      a list of failures that occurred when using it, produce an improved version.
      Preserve the YAML frontmatter structure. Focus on:
      1. Clarifying ambiguous instructions
      2. Adding examples for failure cases
      3. Strengthening guardrails
      4. Improving trigger description accuracy`,
    messages: [{
      role: "user",
      content: `Current skill:\n${currentSkill}\n\nFailures:\n${JSON.stringify(failures)}`
    }]
  });

  // Don't auto-deploy — create a PR for human review
  return {
    originalPath: skillPath,
    proposedContent: refinement.content[0].text,
    failures: failures.length,
    requiresHumanReview: true
  };
}
```

## 5. The Meta-Agent Pattern

An agent that builds other agents:

```markdown
<!-- .claude/agents/meta-agent.md -->
You are a meta-agent. Your job is to create new specialized agents.

When asked to create an agent:
1. Understand the agent's purpose and responsibilities
2. Define its owned files/directories
3. Write its system prompt as a .md file in .claude/agents/
4. Create associated skills in .claude/skills/ if needed
5. Add eval cases for the new agent

Remember: Agent files are SYSTEM PROMPTS, not user prompts.
Include: role, responsibilities, owned resources, communication rules,
and quality criteria.
```

## 6. Weekly Insights (Automated Self-Review)

```javascript
async function generateWeeklyInsights() {
  const [metrics, failures, costs, topQueries] = await Promise.all([
    getWeeklyMetrics(),
    getTopFailures(7),
    getWeeklyCosts(),
    getTopQueryPatterns(7)
  ]);

  return callClaude({
    model: SONNET,
    system: `Generate a weekly performance report for the Claude app.
      Identify: what's working, what's failing, cost trends,
      and 3 specific improvement actions for next week.`,
    messages: [{
      role: "user",
      content: JSON.stringify({ metrics, failures, costs, topQueries })
    }]
  });
}

// Run every Monday
cron.schedule("0 9 * * 1", generateWeeklyInsights);
```

## The Workflow That Scales

Anthropic's recommended pattern across all their tools:

```
Research → Plan → Execute → Review → Ship
```

Apply this to every improvement cycle:
1. **Research**: Analyze metrics and failures
2. **Plan**: Hypothesize fixes, design eval cases
3. **Execute**: Implement prompt/skill changes
4. **Review**: Run evals, compare with baseline
5. **Ship**: Deploy if improved, add to regression suite
