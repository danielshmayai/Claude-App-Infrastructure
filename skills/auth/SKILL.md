---
name: auth
description: >
  Authentication and authorization patterns for Claude-powered apps. Use this skill
  when implementing OAuth 2.1 PKCE flows, JWT token management, MCP server authentication,
  API key handling, or session management. Also trigger when the user needs to secure
  endpoints, manage user sessions, or implement token refresh logic.
---

# Authentication Skill

Covers all auth patterns needed for a Claude-powered app: user auth, API key management,
OAuth for MCP servers, and session handling.

## Auth Architecture Overview

```
User Browser
    │
    ▼
┌──────────────┐     ┌───────────────┐
│ Frontend     │────▶│ Auth Endpoint │
│ (login flow) │     │ /api/auth     │
└──────────────┘     └───────┬───────┘
                             │
          ┌──────────────────┼──────────────────┐
          ▼                  ▼                   ▼
   ┌──────────┐     ┌───────────────┐    ┌────────────┐
   │ JWT      │     │ OAuth 2.1     │    │ API Key    │
   │ (user    │     │ PKCE          │    │ (Anthropic │
   │  sessions│     │ (MCP servers) │    │  API)      │
   └──────────┘     └───────────────┘    └────────────┘
```

## JWT Session Management

For authenticating your app's users:

```javascript
import jwt from "jsonwebtoken";

const ACCESS_TTL  = "15m";
const REFRESH_TTL = "7d";

function generateTokens(userId) {
  const access = jwt.sign(
    { sub: userId, type: "access" },
    process.env.JWT_SECRET,
    { expiresIn: ACCESS_TTL }
  );

  const refresh = jwt.sign(
    { sub: userId, type: "refresh" },
    process.env.JWT_SECRET,
    { expiresIn: REFRESH_TTL }
  );

  return { access, refresh };
}

function authMiddleware(req, res, next) {
  const token = req.headers.authorization?.replace("Bearer ", "");
  if (!token) return res.status(401).json({ error: "No token" });

  try {
    const payload = jwt.verify(token, process.env.JWT_SECRET);
    if (payload.type !== "access") throw new Error("Wrong token type");
    req.userId = payload.sub;
    next();
  } catch {
    res.status(401).json({ error: "Invalid token" });
  }
}
```

## OAuth 2.1 PKCE for MCP Servers

MCP servers like Google Calendar and Gmail use OAuth. The PKCE flow
(RFC 7636) is required for public clients:

```javascript
import crypto from "crypto";

// Step 1: Generate PKCE pair
function generatePKCE() {
  const verifier = crypto.randomBytes(32).toString("base64url");
  const challenge = crypto
    .createHash("sha256")
    .update(verifier)
    .digest("base64url");
  return { verifier, challenge };
}

// Step 2: Build authorization URL
function getAuthURL(provider, pkce, state) {
  const configs = {
    google: {
      authUrl: "https://accounts.google.com/o/oauth2/v2/auth",
      scopes: "https://www.googleapis.com/auth/calendar https://www.googleapis.com/auth/gmail.modify"
    }
  };

  const config = configs[provider];
  const params = new URLSearchParams({
    client_id: process.env.OAUTH_CLIENT_ID,
    redirect_uri: `${process.env.APP_URL}/api/auth/callback`,
    response_type: "code",
    scope: config.scopes,
    code_challenge: pkce.challenge,
    code_challenge_method: "S256",
    state,
    access_type: "offline",
    prompt: "consent"
  });

  return `${config.authUrl}?${params}`;
}

// Step 3: Exchange code for tokens
async function exchangeCode(code, verifier) {
  const response = await fetch("https://oauth2.googleapis.com/token", {
    method: "POST",
    headers: { "Content-Type": "application/x-www-form-urlencoded" },
    body: new URLSearchParams({
      client_id: process.env.OAUTH_CLIENT_ID,
      client_secret: process.env.OAUTH_CLIENT_SECRET,
      code,
      code_verifier: verifier,
      grant_type: "authorization_code",
      redirect_uri: `${process.env.APP_URL}/api/auth/callback`
    })
  });

  return response.json(); // { access_token, refresh_token, expires_in }
}
```

## API Key Security

The Anthropic API key must never reach the frontend:

```javascript
// WRONG — key exposed to browser
fetch("https://api.anthropic.com/v1/messages", {
  headers: { "x-api-key": "sk-ant-..." }  // NEVER in frontend code
});

// CORRECT — key stays on your backend
// Frontend calls YOUR backend:
fetch("/api/chat", { method: "POST", body: JSON.stringify({ message: "..." }) });

// Your backend calls Anthropic:
fetch("https://api.anthropic.com/v1/messages", {
  headers: { "x-api-key": process.env.ANTHROPIC_API_KEY }  // Server-side only
});
```

## Token Storage & Refresh

Store OAuth tokens encrypted, refresh before expiry:

```javascript
class TokenManager {
  constructor(db, encryptionKey) {
    this.db = db;
    this.key = encryptionKey;
  }

  async store(userId, provider, tokens) {
    const encrypted = this.encrypt(JSON.stringify(tokens));
    await this.db.query(
      `INSERT INTO oauth_tokens (user_id, provider, tokens, expires_at)
       VALUES ($1, $2, $3, NOW() + INTERVAL '1 hour')
       ON CONFLICT (user_id, provider) DO UPDATE SET tokens = $3, expires_at = NOW() + INTERVAL '1 hour'`,
      [userId, provider, encrypted]
    );
  }

  async getValid(userId, provider) {
    const row = await this.db.query(
      "SELECT tokens, expires_at FROM oauth_tokens WHERE user_id = $1 AND provider = $2",
      [userId, provider]
    );

    if (!row) return null;

    const tokens = JSON.parse(this.decrypt(row.tokens));

    // Refresh if expiring within 5 minutes
    if (new Date(row.expires_at) - Date.now() < 5 * 60 * 1000) {
      const refreshed = await this.refreshToken(provider, tokens.refresh_token);
      await this.store(userId, provider, refreshed);
      return refreshed;
    }

    return tokens;
  }
}
```

## MCP Auth Flows Reference

For deeper understanding of the full MCP authentication chain (RFC 9728, RFC 8414,
RFC 7591, PKCE), refer to the OAuth 2.1 PKCE visualization project which covers
the multi-phase flow in detail.
