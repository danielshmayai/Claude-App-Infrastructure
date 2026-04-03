# SDP Architectural Rules

These rules are non-negotiable and must be enforced in every High-Level Design.
The Architect Guard agent will flag any violation as a blocker.

---

- **RULE-001**: **No new databases.** Never introduce a new database or data store. All persistence must reuse existing SDP data stores (relational DB, cache, blob storage) already provisioned for the platform.

- **RULE-002**: **API Gateway is mandatory.** All service-to-service and client-to-service calls must go through the SDP API Gateway. No direct HTTP calls between microservices are permitted.

- **RULE-003**: **Reuse SDP SSO/OAuth.** Authentication and session management must use the existing SDP SSO and OAuth 2.0 system. No custom auth implementations, no new identity providers.

- **RULE-004**: **Use SDP Attachments service.** Any file upload, binary storage, or document management must use the existing SDP Attachments service. Do not introduce S3 buckets, GCS, or any other storage directly.

- **RULE-005**: **Rate limiting at the gateway.** Rate limiting and throttling must be applied at the API Gateway level. Individual services must not implement their own rate limiting logic.

---

*To add a new rule, append a `RULE-NNN` entry to this file and restart the application.*
