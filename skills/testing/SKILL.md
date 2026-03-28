---
name: testing
description: >
  Testing, evaluation, and quality assurance for Claude-powered apps. Use this skill
  when writing test cases for Claude outputs, building evaluation pipelines, running
  A/B comparisons between prompts, implementing CI/CD quality gates for AI outputs,
  regression testing agent behaviors, or measuring skill performance. Also trigger for
  prompt eval frameworks, assertion-based testing, and automated code review with Claude.
---

# Testing & Evaluation Skill

AI outputs are non-deterministic. Testing them requires different strategies
than traditional software testing.

## Testing Pyramid for Claude Apps

```
         ▲
        /  \      Manual QA / Human Review
       /    \     (highest value, lowest frequency)
      /──────\
     /        \   Agent Integration Tests
    /          \  (multi-step workflows, MCP interactions)
   /────────────\
  /              \ Unit Tests for Deterministic Code
 /                \ (parsers, routers, formatters, hooks)
/──────────────────\
     Prompt Evals    (systematic prompt quality measurement)
```

## 1. Prompt Evaluation Framework

```javascript
// evals/eval-runner.js
class PromptEvalRunner {
  constructor(config) {
    this.model = config.model;
    this.runs = config.runsPerEval || 3; // Run each eval 3x for reliability
  }

  async runEval(evalCase) {
    const results = [];

    for (let i = 0; i < this.runs; i++) {
      const response = await callClaude({
        model: this.model,
        system: evalCase.system,
        messages: [{ role: "user", content: evalCase.prompt }]
      });

      const text = response.content[0].text;
      const assertions = evalCase.assertions.map(assertion => ({
        name: assertion.name,
        passed: this.checkAssertion(assertion, text),
      }));

      results.push({ run: i + 1, text, assertions });
    }

    return {
      evalId: evalCase.id,
      passRate: this.calculatePassRate(results),
      results
    };
  }

  checkAssertion(assertion, text) {
    switch (assertion.type) {
      case "contains":     return text.includes(assertion.value);
      case "not_contains": return !text.includes(assertion.value);
      case "matches":      return new RegExp(assertion.value).test(text);
      case "json_valid":   try { JSON.parse(text); return true; } catch { return false; }
      case "length_max":   return text.length <= assertion.value;
      case "length_min":   return text.length >= assertion.value;
      case "llm_judge":    return this.llmJudge(assertion.criteria, text);
      default:             return false;
    }
  }

  async llmJudge(criteria, output) {
    const judgment = await callClaude({
      model: "claude-haiku-4-5-20251001",
      system: "You are a strict evaluator. Respond with PASS or FAIL only.",
      messages: [{
        role: "user",
        content: `Criteria: ${criteria}\n\nOutput to evaluate:\n${output}`
      }]
    });
    return judgment.content[0].text.trim() === "PASS";
  }
}
```

## 2. Eval Case Format

```json
{
  "skill_name": "octane",
  "evals": [
    {
      "id": "defect-fetch",
      "prompt": "Get details for defect 2045",
      "system": "You have access to Octane MCP tools.",
      "assertions": [
        { "name": "uses_correct_tool", "type": "contains", "value": "get_defect" },
        { "name": "correct_workspace", "type": "contains", "value": "1003" },
        { "name": "never_uses_1002", "type": "not_contains", "value": "1002" }
      ]
    },
    {
      "id": "comment-create",
      "prompt": "Add a comment 'Fixed in build 42' to defect 1001",
      "assertions": [
        { "name": "uses_text_param", "type": "contains", "value": "\"text\"" },
        { "name": "not_comment_param", "type": "not_contains", "value": "\"comment\"" },
        { "name": "quality_check", "type": "llm_judge", "criteria": "Does the response use create_comment with the text parameter (not comment parameter)?" }
      ]
    }
  ]
}
```

## 3. CI/CD Integration

### GitHub Actions: AI Output Quality Gate

```yaml
# .github/workflows/ai-quality.yml
name: AI Quality Gate
on: [pull_request]

jobs:
  eval-prompts:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4

      - name: Run prompt evals
        env:
          ANTHROPIC_API_KEY: ${{ secrets.ANTHROPIC_API_KEY }}
        run: |
          node evals/run-all.js --threshold 0.85
          # Fails if pass rate drops below 85%

      - name: Compare with baseline
        run: |
          node evals/compare.js \
            --baseline evals/baseline-results.json \
            --current evals/current-results.json \
            --max-regression 5
          # Fails if any eval regresses more than 5%
```

### Claude-Powered PR Review

```yaml
  ai-code-review:
    runs-on: ubuntu-latest
    steps:
      - name: Claude Code Review
        run: |
          DIFF=$(git diff origin/main...HEAD)
          claude -p "Review this diff for:
            1. Security vulnerabilities
            2. Breaking API changes
            3. Missing error handling
            4. Test coverage gaps
            Format as JSON with severity levels.
            
            $DIFF"
```

## 4. Regression Testing for Agent Behavior

```javascript
// Track agent decisions over time
class AgentRegressionTracker {
  async recordBaseline(testSuite) {
    const results = {};
    for (const test of testSuite) {
      results[test.id] = await this.runAndRecord(test);
    }
    await fs.writeFile("evals/baseline.json", JSON.stringify(results, null, 2));
  }

  async checkRegression(testSuite) {
    const baseline = JSON.parse(await fs.readFile("evals/baseline.json"));
    const regressions = [];

    for (const test of testSuite) {
      const current = await this.runAndRecord(test);
      const base = baseline[test.id];

      if (current.passRate < base.passRate - 0.05) {
        regressions.push({
          testId: test.id,
          baselinePassRate: base.passRate,
          currentPassRate: current.passRate,
          delta: current.passRate - base.passRate
        });
      }
    }

    return { regressions, passed: regressions.length === 0 };
  }
}
```

## 5. A/B Prompt Comparison

```javascript
async function comparePrompts(promptA, promptB, evalCases) {
  const runner = new PromptEvalRunner({ model: SONNET, runsPerEval: 5 });
  const resultsA = await Promise.all(evalCases.map(e => runner.runEval({ ...e, system: promptA })));
  const resultsB = await Promise.all(evalCases.map(e => runner.runEval({ ...e, system: promptB })));

  return {
    promptA: { avgPassRate: avg(resultsA.map(r => r.passRate)) },
    promptB: { avgPassRate: avg(resultsB.map(r => r.passRate)) },
    winner: avg(resultsA.map(r => r.passRate)) > avg(resultsB.map(r => r.passRate)) ? "A" : "B"
  };
}
```
