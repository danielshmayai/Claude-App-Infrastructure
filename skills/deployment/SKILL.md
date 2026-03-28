---
name: deployment
description: >
  Production deployment, CI/CD, and infrastructure patterns for Claude-powered apps.
  Use this skill when deploying to production, setting up GitHub Actions, configuring
  Docker, implementing blue-green deployments, managing environment configs, or setting
  up monitoring and observability. Also trigger for Kubernetes, cloud deployment,
  health checks, and production readiness reviews.
---

# Deployment Skill

Getting a Claude-powered app from development to production with proper CI/CD,
monitoring, and reliability.

## GitHub Actions: Full CI/CD Pipeline

```yaml
# .github/workflows/deploy.yml
name: Build, Test, Deploy

on:
  push:
    branches: [main]
  pull_request:
    branches: [main]

env:
  NODE_VERSION: "20"

jobs:
  # ─── Lint & Type Check ──────────────────────────────
  quality:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
      - uses: actions/setup-node@v4
        with: { node-version: "${{ env.NODE_VERSION }}" }
      - run: npm ci
      - run: npm run lint
      - run: npm run typecheck

  # ─── Unit Tests ─────────────────────────────────────
  test:
    runs-on: ubuntu-latest
    needs: quality
    steps:
      - uses: actions/checkout@v4
      - uses: actions/setup-node@v4
        with: { node-version: "${{ env.NODE_VERSION }}" }
      - run: npm ci
      - run: npm test -- --coverage
      - uses: actions/upload-artifact@v4
        with:
          name: coverage
          path: coverage/

  # ─── AI Quality Gate ────────────────────────────────
  ai-evals:
    runs-on: ubuntu-latest
    needs: quality
    steps:
      - uses: actions/checkout@v4
      - uses: actions/setup-node@v4
        with: { node-version: "${{ env.NODE_VERSION }}" }
      - run: npm ci
      - name: Run prompt evals
        env:
          ANTHROPIC_API_KEY: ${{ secrets.ANTHROPIC_API_KEY }}
        run: node evals/run-all.js --threshold 0.85

  # ─── Security Scan ─────────────────────────────────
  security:
    runs-on: ubuntu-latest
    needs: quality
    steps:
      - uses: actions/checkout@v4
      - run: npm audit --production
      - name: Check for secrets
        run: |
          if grep -rn "sk-ant-\|ANTHROPIC_API_KEY=" --include="*.{js,ts,json}" .; then
            echo "::error::API key found in source code!"
            exit 1
          fi

  # ─── Build & Push Docker ────────────────────────────
  build:
    runs-on: ubuntu-latest
    needs: [test, ai-evals, security]
    if: github.ref == 'refs/heads/main'
    steps:
      - uses: actions/checkout@v4
      - uses: docker/setup-buildx-action@v3
      - uses: docker/login-action@v3
        with:
          registry: ghcr.io
          username: ${{ github.actor }}
          password: ${{ secrets.GITHUB_TOKEN }}
      - uses: docker/build-push-action@v5
        with:
          push: true
          tags: ghcr.io/${{ github.repository }}:${{ github.sha }}
          cache-from: type=gha
          cache-to: type=gha,mode=max

  # ─── Deploy ─────────────────────────────────────────
  deploy:
    runs-on: ubuntu-latest
    needs: build
    environment: production
    steps:
      - name: Deploy to production
        run: |
          # Your deployment command here
          # kubectl set image deployment/app app=ghcr.io/${{ github.repository }}:${{ github.sha }}
          echo "Deploying ${{ github.sha }}"
```

## Docker: Production Dockerfile

```dockerfile
# Dockerfile
FROM node:20-alpine AS builder
WORKDIR /app
COPY package*.json ./
RUN npm ci --only=production
COPY . .
RUN npm run build

FROM node:20-alpine AS runner
WORKDIR /app
RUN addgroup --system app && adduser --system app --ingroup app

COPY --from=builder --chown=app:app /app/dist ./dist
COPY --from=builder --chown=app:app /app/node_modules ./node_modules
COPY --from=builder --chown=app:app /app/package.json ./
COPY --from=builder --chown=app:app /app/config ./config
COPY --from=builder --chown=app:app /app/skills ./skills

USER app
EXPOSE 3000

HEALTHCHECK --interval=30s --timeout=5s --retries=3 \
  CMD wget -qO- http://localhost:3000/health || exit 1

CMD ["node", "dist/server.js"]
```

## Health Check Endpoints

```javascript
app.get("/health", (_, res) => res.json({ status: "ok" }));

app.get("/health/detailed", async (_, res) => {
  const checks = {
    database: await checkDB(),
    redis: await checkRedis(),
    anthropic_api: await checkAnthropicAPI(),
    mcp_servers: await checkMCPServers(),
  };

  const allHealthy = Object.values(checks).every(c => c.status === "ok");
  res.status(allHealthy ? 200 : 503).json({ status: allHealthy ? "ok" : "degraded", checks });
});
```

## Monitoring & Observability

### Metrics to Track

```javascript
const metrics = {
  // API performance
  "claude_api_latency_ms":       { type: "histogram", buckets: [100, 500, 1000, 5000, 15000] },
  "claude_api_errors_total":     { type: "counter", labels: ["model", "error_code"] },
  "claude_api_tokens_total":     { type: "counter", labels: ["model", "direction"] },
  "claude_api_cost_usd":         { type: "counter", labels: ["model"] },

  // MCP server health
  "mcp_server_latency_ms":       { type: "histogram", labels: ["server_name"] },
  "mcp_server_errors_total":     { type: "counter", labels: ["server_name", "error_type"] },
  "mcp_tool_calls_total":        { type: "counter", labels: ["server_name", "tool_name"] },

  // User experience
  "conversation_length":         { type: "histogram" },
  "response_time_ms":            { type: "histogram" },
  "user_satisfaction_score":     { type: "gauge" },
};
```

## Environment Management

```
.env.development    ← Local dev (localhost URLs, debug logging)
.env.staging        ← Staging (real APIs, reduced rate limits)
.env.production     ← Production (full config, strict security)
```

Never commit `.env` files. Use CI/CD secrets for production values.

## Production Readiness Checklist

- [ ] All API keys in environment variables
- [ ] Health check endpoints responding
- [ ] Rate limiting configured
- [ ] Audit logging enabled
- [ ] Error tracking (Sentry/Datadog) configured
- [ ] MCP server health monitoring
- [ ] Token cost monitoring with alerts
- [ ] PII filtering on responses
- [ ] Prompt eval pass rate > 85%
- [ ] Docker image scanned for vulnerabilities
- [ ] CORS restricted to known origins
- [ ] SSL/TLS on all endpoints
- [ ] Backup and recovery plan for conversation data
