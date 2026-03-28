# CLAUDE.md — Project Configuration Template

## Project Overview
<!-- Describe your project in 2-3 sentences -->
This is a Claude-powered application using the Claude App Infrastructure framework.
Backend: Node.js + Express | Frontend: React + Vite | Database: PostgreSQL

## Architecture
- MCP Servers: Octane (workSpaceId: 1003, sharedSpaceId: 1001), Google Calendar, Gmail
- Model routing: Haiku for classification, Sonnet for general work, Opus for reasoning
- Skills: Loaded on demand from skills/ directory

## Key Commands
- `npm run dev`       — Start development server
- `npm run test`      — Run test suite
- `npm run eval`      — Run prompt evaluations
- `npm run lint`      — ESLint + Prettier
- `npm run build`     — Production build
- `npm run deploy`    — Deploy to production

## Coding Standards
- TypeScript strict mode
- All API responses use `{ data, error }` shape
- Use Zod for runtime validation
- Errors must be user-friendly, not stack traces
- All MCP tool calls wrapped in try/catch with retry logic
- Never hardcode workSpaceId, sharedSpaceId, or API keys

## MCP Configuration
- Octane: workSpaceId=1003, sharedSpaceId=1001 (NOT 1002)
- create_comment uses `text` param, NOT `comment`
- fetch_My_Work_Items may return empty on first call — retry

## Testing Requirements
- All prompt changes require eval pass rate >= 85%
- New skills require at least 3 eval cases
- PR reviews must include security check

## When Compacting
Preserve: list of modified files, current test status, active defect IDs,
MCP tool parameter discoveries, and any failing eval cases being investigated.
