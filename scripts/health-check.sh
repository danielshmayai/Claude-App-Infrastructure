#!/bin/bash
# health-check.sh — Verify MCP server connectivity
# Usage: ./scripts/health-check.sh

set -e

# Load env
if [ -f .env ]; then
  export $(grep -v '^#' .env | xargs)
fi

echo "🏥 MCP Server Health Check"
echo "=========================="

check_server() {
  local name=$1
  local url=$2

  if [ -z "$url" ] || [ "$url" = "null" ]; then
    echo "  ⏭️  $name: Not configured"
    return
  fi

  # Try HTTP connection (timeout 5s)
  if curl -s --max-time 5 -o /dev/null -w "%{http_code}" "$url" 2>/dev/null | grep -q "200\|404\|405"; then
    echo "  ✅ $name: Reachable ($url)"
  else
    echo "  ❌ $name: UNREACHABLE ($url)"
    echo "     → Check if the server is running"
    echo "     → Verify the URL in .env"
  fi
}

echo ""
echo "MCP Servers:"
check_server "Octane MCP"          "${MCP_OCTANE_URL}"
check_server "Google Calendar MCP" "${MCP_GOOGLE_CALENDAR_URL}"
check_server "Gmail MCP"           "${MCP_GMAIL_URL}"

echo ""
echo "External Services:"

# Check Anthropic API
if [ -n "$ANTHROPIC_API_KEY" ]; then
  echo "  ✅ Anthropic API Key: Configured"
else
  echo "  ❌ Anthropic API Key: NOT SET"
fi

# Check Database
if [ -n "$DATABASE_URL" ]; then
  if pg_isready -d "$DATABASE_URL" 2>/dev/null; then
    echo "  ✅ PostgreSQL: Connected"
  else
    echo "  ⚠️  PostgreSQL: Configured but not reachable ($DATABASE_URL)"
  fi
else
  echo "  ⏭️  PostgreSQL: Not configured"
fi

# Check Redis
if [ -n "$REDIS_URL" ]; then
  if redis-cli -u "$REDIS_URL" ping 2>/dev/null | grep -q "PONG"; then
    echo "  ✅ Redis: Connected"
  else
    echo "  ⚠️  Redis: Configured but not reachable"
  fi
else
  echo "  ⏭️  Redis: Not configured"
fi

echo ""
echo "Done."
