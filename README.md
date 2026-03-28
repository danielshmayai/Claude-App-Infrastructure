# Claude App Infrastructure

A complete, production-grade framework for building Claude-powered applications
with MCP integration, multi-agent orchestration, and self-improving feedback loops.

Based on Anthropic's official best practices from:
- [Building Effective Agents](https://www.anthropic.com/research/building-effective-agents)
- [Code Execution with MCP](https://www.anthropic.com/engineering/code-execution-with-mcp)
- [Multi-Agent Research System](https://www.anthropic.com/engineering/multi-agent-research-system)
- Claude Code Advanced Patterns (Subagents, Hooks, Skills, Agent Teams)

---

## Architecture

```
┌─────────────────────────────────────────────────────────┐
│                    Frontend (React)                      │
│         Chat UI · File Upload · Streaming Display        │
└──────────────────────┬──────────────────────────────────┘
                       │ SSE Stream
┌──────────────────────▼──────────────────────────────────┐
│                     Backend                              │
│  ┌──────────┐  ┌──────────────┐  ┌───────────────────┐  │
│  │ Router   │→ │ Skill Engine │→ │ Claude API Client  │  │
│  │ (Haiku)  │  │ (on-demand)  │  │ (stream + retry)   │  │
│  └──────────┘  └──────────────┘  └────────┬──────────┘  │
│                                           │              │
│  ┌────────────────────────────────────────▼──────────┐  │
│  │              MCP Orchestrator                      │  │
│  │  ┌─────────┐ ┌──────────┐ ┌────────┐ ┌─────────┐ │  │
│  │  │ Octane  │ │ Calendar │ │ Gmail  │ │ Custom  │ │  │
│  │  └─────────┘ └──────────┘ └────────┘ └─────────┘ │  │
│  └───────────────────────────────────────────────────┘  │
│                                                          │
│  ┌──────────┐ ┌──────────┐ ┌──────────┐ ┌───────────┐  │
│  │ Hooks    │ │ Security │ │ Memory   │ │ Feedback  │  │
│  │ Engine   │ │ Layer    │ │ Manager  │ │ Loop      │  │
│  └──────────┘ └──────────┘ └──────────┘ └───────────┘  │
└──────────────────────────────────────────────────────────┘
```

---

## What's Inside

### Core Configuration
| File | Purpose |
|------|---------|
| `SKILL.md` | Master skill — architecture overview & skill routing table |
| `CONFIG.md` | Central config reference — env vars, MCP registry, model routing |
| `.claude/CLAUDE.md` | Project instructions template for Claude Code |
| `.claude/settings.json` | Hooks, permissions, and model config |

### 14 Production Skills
| Skill | What It Covers |
|-------|----------------|
| `octane` | ALM Octane MCP integration (defects, features, comments) |
| `claude-api` | Anthropic API patterns (streaming, tool use, structured output) |
| `mcp-orchestrator` | Multi-server coordination, intent-based routing |
| `file-processor` | Upload → base64 → Claude API pipeline |
| `auth` | OAuth 2.1 PKCE, JWT sessions, API key management |
| `hooks` | Lifecycle hooks — PreToolUse, PostToolUse, SessionStart |
| `agents` | Multi-agent orchestration (orchestrator-workers, agent teams) |
| `token-optimization` | 98.7% token reduction via code execution with MCP |
| `testing` | Prompt evals, regression testing, CI/CD quality gates |
| `memory-context` | CLAUDE.md hierarchy, RAG, compaction, cross-session memory |
| `security` | Input sanitization, PII filtering, audit logging, sandboxing |
| `deployment` | GitHub Actions CI/CD, Docker, health checks, monitoring |
| `performance` | Streaming, parallel processing, caching, load testing |
| `self-improvement` | Feedback loops, prompt optimization, skill auto-refinement |

### Agent Definitions
| Agent | Role |
|-------|------|
| `backend-architect` | API design, MCP orchestration, database |
| `security-auditor` | Code review for vulnerabilities |
| `qa-tester` | Eval cases, regression testing, quality gates |

### Config Files
| File | Purpose |
|------|---------|
| `config/mcp-registry.json` | MCP server URLs, tools, attach_when rules |
| `config/model-router.json` | Model selection rules per task type |
| `config/skills-manifest.json` | Auto-generated skill index |

### Scripts
| Script | Purpose |
|--------|---------|
| `scripts/scaffold.sh` | Generate new project from template |
| `scripts/discover-skills.sh` | Scan and index all skills |
| `scripts/health-check.sh` | Verify MCP server connectivity |

### References
| File | Purpose |
|------|---------|
| `references/mcp-patterns.md` | 5 MCP integration patterns + anti-patterns |
| `references/conversation-mgmt.md` | DB schema, context strategies, state injection |

---

## Quick Start

```bash
# 1. Scaffold a new project
./scripts/scaffold.sh my-app --backend node --with-mcp

# 2. Configure
cd my-app
cp .env.example .env
# Edit .env with your API keys

# 3. Read the skills
# Start with SKILL.md (master), then dive into specific skills as needed

# 4. Develop
cd backend && npm install && npm run dev
```

---

## Key Design Principles

1. **Skills are self-contained** — Each skill has everything needed to execute
2. **Config is centralized** — All env vars and server URLs in CONFIG.md
3. **MCP servers are lazy-attached** — Only connect what's needed per request
4. **Models are right-sized** — Haiku for routing, Sonnet for work, Opus for reasoning
5. **Hooks are deterministic** — CLAUDE.md is advisory; hooks are guaranteed
6. **Everything improves** — Feedback loops and evals drive continuous optimization
7. **Start simple** — Single prompt → chain → router → orchestrator (only escalate when proven)
