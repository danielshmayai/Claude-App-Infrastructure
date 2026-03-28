---
name: security
description: >
  Security patterns for Claude-powered applications. Use this skill when implementing
  input sanitization, output filtering, prompt injection defense, API key management,
  PII detection, sandboxing, permission models, audit logging, rate limiting, or any
  security hardening for AI-powered apps. Also trigger for MCP security concerns,
  tool permission models, and data exfiltration prevention.
---

# Security Skill

AI applications introduce unique attack surfaces: prompt injection, tool misuse,
data exfiltration through tool chains, and PII leakage. This skill covers defenses.

## Threat Model for Claude Apps

| Threat                    | Vector                                   | Defense                          |
|---------------------------|------------------------------------------|----------------------------------|
| Prompt injection          | User input manipulates system behavior   | Input sanitization + validation  |
| Tool misuse               | Claude calls tools in unintended ways    | PreToolUse hooks + permissions   |
| Data exfiltration         | Combining tools to leak data             | Tool chain analysis + isolation  |
| PII in responses          | Claude includes sensitive data in output | Output filtering                 |
| API key exposure          | Keys leak to frontend or logs            | Env vars + server-side only      |
| Lookalike MCP tools       | Malicious tools replace trusted ones     | Tool verification + pinning      |
| Excessive permissions     | Tools have more access than needed       | Least privilege per tool         |

## 1. Input Sanitization

```javascript
function sanitizeUserInput(input) {
  // Remove common injection patterns
  const sanitized = input
    .replace(/<<|>>/g, "")                    // Remove heredoc markers
    .replace(/\x00/g, "")                     // Remove null bytes
    .replace(/\r\n|\r/g, "\n")               // Normalize line endings
    .trim();

  // Detect prompt injection attempts
  const injectionPatterns = [
    /ignore (?:all )?(?:previous |prior |above )?instructions/i,
    /you are now/i,
    /system:\s/i,
    /\[INST\]/i,
    /\<\|(?:im_start|system)\|\>/i,
  ];

  const suspicious = injectionPatterns.some(p => p.test(sanitized));

  return { text: sanitized, suspicious, original: input };
}
```

## 2. Output Filtering (PII Detection)

```javascript
function filterPII(output) {
  const patterns = {
    ssn:         /\b\d{3}-\d{2}-\d{4}\b/g,
    credit_card: /\b\d{4}[\s-]?\d{4}[\s-]?\d{4}[\s-]?\d{4}\b/g,
    email:       /\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Z|a-z]{2,}\b/g,
    phone:       /\b(?:\+?1[-.]?)?\(?\d{3}\)?[-.\s]?\d{3}[-.\s]?\d{4}\b/g,
    api_key:     /\b(?:sk-|pk-|key-)[a-zA-Z0-9]{20,}\b/g,
  };

  let filtered = output;
  const detections = [];

  for (const [type, pattern] of Object.entries(patterns)) {
    const matches = filtered.match(pattern);
    if (matches) {
      detections.push({ type, count: matches.length });
      filtered = filtered.replace(pattern, `[${type.toUpperCase()}_REDACTED]`);
    }
  }

  return { text: filtered, piiDetected: detections.length > 0, detections };
}
```

## 3. Tool Permission Model

```javascript
const toolPermissions = {
  "get_defect":         { level: "read",  requiresApproval: false },
  "create_comment":     { level: "write", requiresApproval: false },
  "delete_defect":      { level: "admin", requiresApproval: true  },
  "fetch_My_Work_Items":{ level: "read",  requiresApproval: false },
  "search_messages":    { level: "read",  requiresApproval: false },
  "create_draft":       { level: "write", requiresApproval: true  },
};

function checkToolPermission(toolName, userRole) {
  const perm = toolPermissions[toolName];
  if (!perm) return { allowed: false, reason: "Unknown tool" };

  const roleHierarchy = { viewer: 0, editor: 1, admin: 2 };
  const levelRequired = { read: 0, write: 1, admin: 2 };

  if (roleHierarchy[userRole] < levelRequired[perm.level]) {
    return { allowed: false, reason: `Requires ${perm.level} access` };
  }

  return { allowed: true, requiresApproval: perm.requiresApproval };
}
```

## 4. Audit Logging

```sql
CREATE TABLE audit_log (
  id              UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  timestamp       TIMESTAMPTZ DEFAULT NOW(),
  user_id         UUID NOT NULL,
  conversation_id UUID,
  action          TEXT NOT NULL,
  tool_name       TEXT,
  tool_input      JSONB,
  tool_output     JSONB,
  model           TEXT,
  tokens_used     INTEGER,
  cost_usd        DECIMAL(10,6),
  pii_detected    BOOLEAN DEFAULT FALSE,
  flagged         BOOLEAN DEFAULT FALSE,
  ip_address      INET
);

CREATE INDEX idx_audit_user     ON audit_log(user_id, timestamp);
CREATE INDEX idx_audit_flagged  ON audit_log(flagged) WHERE flagged = true;
```

## 5. Rate Limiting

```javascript
const rateLimit = {
  perUser: {
    requests:    { max: 100, window: "1h" },
    tokens:      { max: 500000, window: "1h" },
    toolCalls:   { max: 200, window: "1h" },
    costUSD:     { max: 5.00, window: "24h" },
  },
  global: {
    requests:    { max: 10000, window: "1m" },
  }
};
```

## 6. Sandboxing for Code Execution

If your app lets Claude execute code (code interpreter pattern):

```javascript
// Use Docker for isolation
async function sandboxedExec(code, language) {
  const container = await docker.createContainer({
    Image: `sandbox-${language}:latest`,
    Cmd: [language, "-c", code],
    HostConfig: {
      Memory: 256 * 1024 * 1024,    // 256MB max
      CpuPeriod: 100000,
      CpuQuota: 50000,              // 50% CPU
      NetworkDisabled: true,         // No network access
      ReadonlyRootfs: true,
      SecurityOpt: ["no-new-privileges"],
    },
    StopTimeout: 10,                 // 10s max execution
  });

  await container.start();
  const output = await container.wait();
  const logs = await container.logs({ stdout: true, stderr: true });
  await container.remove();

  return { output: logs.toString(), exitCode: output.StatusCode };
}
```

## 7. MCP Security Checklist

- [ ] Verify MCP server identity before connecting (check URLs against registry)
- [ ] Use HTTPS for all remote MCP connections
- [ ] Implement tool pinning — reject unexpected tool names from servers
- [ ] Monitor for tool definition changes that could indicate compromise
- [ ] Apply least-privilege: only attach servers needed for the current request
- [ ] Log all tool calls for audit trail
- [ ] Rate-limit tool calls per user
- [ ] Never pass user secrets through tool parameters
