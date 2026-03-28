#!/bin/bash
# scaffold.sh — Generate a new Claude-powered app from the infrastructure template
# Usage: ./scripts/scaffold.sh <project-name> [--backend node|python] [--with-mcp]

set -e

PROJECT_NAME="${1:?Usage: scaffold.sh <project-name> [--backend node|python] [--with-mcp]}"
BACKEND="node"
WITH_MCP=false

# Parse flags
shift
while [[ $# -gt 0 ]]; do
  case $1 in
    --backend) BACKEND="$2"; shift 2 ;;
    --with-mcp) WITH_MCP=true; shift ;;
    *) echo "Unknown flag: $1"; exit 1 ;;
  esac
done

echo "🔨 Scaffolding: $PROJECT_NAME (backend: $BACKEND, MCP: $WITH_MCP)"

# Create project structure
mkdir -p "$PROJECT_NAME"/{frontend/src/{components,hooks,services},backend/{routes,services,middleware},config,skills}

# Copy config files
cp config/mcp-registry.json "$PROJECT_NAME/config/"
cp config/model-router.json "$PROJECT_NAME/config/"
cp config/skills-manifest.json "$PROJECT_NAME/config/"

# Copy skills
cp -r skills/* "$PROJECT_NAME/skills/"

# Copy CONFIG.md
cp CONFIG.md "$PROJECT_NAME/"

# Generate .env.example
cat > "$PROJECT_NAME/.env.example" << 'EOF'
ANTHROPIC_API_KEY=sk-ant-...
CLAUDE_MODEL_PRIMARY=claude-sonnet-4-20250514
CLAUDE_MODEL_FAST=claude-haiku-4-5-20251001
CLAUDE_MODEL_ADVANCED=claude-opus-4-6
CLAUDE_MAX_TOKENS=4096

MCP_OCTANE_URL=http://localhost:8080/mcp
MCP_OCTANE_SHARED_SPACE_ID=1001
MCP_OCTANE_WORKSPACE_ID=1003
MCP_GOOGLE_CALENDAR_URL=https://gcal.mcp.claude.com/mcp
MCP_GMAIL_URL=https://gmail.mcp.claude.com/mcp

DATABASE_URL=postgresql://user:pass@localhost:5432/claude_app
REDIS_URL=redis://localhost:6379

JWT_SECRET=change-me-in-production
APP_PORT=3000
APP_ENV=development
LOG_LEVEL=debug
EOF

# Generate .gitignore
cat > "$PROJECT_NAME/.gitignore" << 'EOF'
node_modules/
.env
*.log
dist/
__pycache__/
.venv/
EOF

# Generate README
cat > "$PROJECT_NAME/README.md" << EOF
# $PROJECT_NAME

Built with [Claude App Infrastructure](../README.md).

## Quick Start

\`\`\`bash
cp .env.example .env
# Edit .env with your API keys

# Backend
cd backend && npm install && npm run dev

# Frontend
cd frontend && npm install && npm run dev
\`\`\`

## Architecture

See \`CONFIG.md\` for full configuration reference.
See \`skills/\` for modular capability definitions.
EOF

# Backend-specific scaffolding
if [ "$BACKEND" = "node" ]; then
  cat > "$PROJECT_NAME/backend/package.json" << EOF
{
  "name": "${PROJECT_NAME}-backend",
  "version": "1.0.0",
  "type": "module",
  "scripts": {
    "dev": "node --watch server.js",
    "start": "node server.js"
  },
  "dependencies": {
    "express": "^4.18.0",
    "cors": "^2.8.0",
    "dotenv": "^16.0.0",
    "jsonwebtoken": "^9.0.0",
    "multer": "^1.4.0"
  }
}
EOF

  cat > "$PROJECT_NAME/backend/server.js" << 'EOF'
import "dotenv/config";
import express from "express";
import cors from "cors";

const app = express();
app.use(cors());
app.use(express.json());

// Health check
app.get("/health", (_, res) => res.json({ status: "ok" }));

// Chat endpoint — see skills/claude-api/SKILL.md for patterns
app.post("/api/chat", async (req, res) => {
  // TODO: Implement using claude-api and mcp-orchestrator skills
  res.json({ message: "Implement me — see skills/claude-api/SKILL.md" });
});

const PORT = process.env.APP_PORT || 3000;
app.listen(PORT, () => console.log(`Server running on :${PORT}`));
EOF
fi

# Docker Compose
cat > "$PROJECT_NAME/docker-compose.yml" << 'EOF'
version: "3.9"
services:
  backend:
    build: ./backend
    ports:
      - "${APP_PORT:-3000}:3000"
    env_file: .env
    depends_on:
      - db
      - redis

  frontend:
    build: ./frontend
    ports:
      - "5173:5173"

  db:
    image: postgres:16-alpine
    environment:
      POSTGRES_DB: claude_app
      POSTGRES_USER: user
      POSTGRES_PASSWORD: pass
    volumes:
      - pgdata:/var/lib/postgresql/data
    ports:
      - "5432:5432"

  redis:
    image: redis:7-alpine
    ports:
      - "6379:6379"

volumes:
  pgdata:
EOF

echo ""
echo "✅ Project scaffolded: $PROJECT_NAME/"
echo ""
echo "Next steps:"
echo "  1. cd $PROJECT_NAME"
echo "  2. cp .env.example .env"
echo "  3. Edit .env with your API keys"
echo "  4. Read CONFIG.md for full configuration guide"
echo "  5. Read skills/ for capability patterns"
echo ""
