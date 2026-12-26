# Security Policy

## Supported Versions

LLM Fusion follows continuous deployment. All security updates apply to the latest `master` branch immediately upon merge.

| Version | Supported          |
| ------- | ------------------ |
| master  | :white_check_mark: |
| < master| :x:                |

## Reporting a Vulnerability

**Do not open a public GitHub issue for security vulnerabilities.**

### Responsible Disclosure Process

1. **Email**: Send details to `security@llmfusion.app`
   - Include: vulnerability description, steps to reproduce, potential impact
   - Expected response: 48 hours (business days)
   
2. **Encryption** (optional): For sensitive details, use PGP key:
   - Key ID: `0xXXXXXXXXXXXXXXXX` (fetch from keys.openpgp.org)
   - Fingerprint available on request via email

3. **What to expect**:
   - Acknowledgment within 48 hours
   - Triage and severity assessment within 5 business days
   - Fix timeline based on severity:
     - **Critical** (RCE, auth bypass, data leak): 24-72 hours
     - **High** (privilege escalation, IDOR): 1 week
     - **Medium** (CSRF, information disclosure): 2 weeks
     - **Low** (best practice deviations): Next release cycle
   
4. **Disclosure**: We coordinate disclosure with the reporter. Typical timeline: fix deployed + 30 days.

### Scope

**In scope:**
- `backend/` (FastAPI, auth, billing, gateway)
- `frontend/` (React SPA)
- `gateway/` (anonymization, vault, audit)
- `ner_service/` (GLiNER sidecar)
- Production infrastructure (Cloudflare Workers/Pages, Railway)
- Authentication, authorization, session management
- Payment processing (Stripe integration)
- PII handling and anonymization

**Out of scope:**
- Third-party integrations (OpenRouter, Stripe, Klaviyo, Sentry) — report directly to them
- Denial-of-service (unless it bypasses rate limits)
- Social engineering / phishing
- Physical security
- Legacy branches (only `master` is supported)

### Bug Bounty

We do not currently operate a formal bug bounty program. We acknowledge and credit responsible disclosures at our discretion.

## Security Controls

### Authentication & Authorization
- Email verification required before login (P2-17)
- MFA support (TOTP + backup codes)
- JWT + httpOnly cookie sessions with rotation
- Password: bcrypt, min 8 chars
- reCAPTCHA v3 on signup

### Data Protection
- PII anonymization gateway (fail-closed)
- HMAC-token vault for tokenized entities
- Hash-chained audit log (tamper-evident)
- Per-org key isolation (BYOK supported)
- Credit card data: never touches our servers (Stripe.js tokenization)

### Infrastructure
- Cloudflare Workers (V8 isolates, no shared state)
- Railway (Postgres, Redis) — encrypted at rest
- Secrets: env vars only, never in code/config
- Dependencies: pip-audit + npm audit in CI (weekly)

### Monitoring
- Sentry (error tracking, PII redacted)
- PostHog (product analytics, consent-gated)
- Stripe webhooks (payment lifecycle)
- Audit log viewer (operator console)

## Compliance Notes

- **GDPR**: Right to erasure via `DELETE /api/auth/me` (cascades to conversations, billing, audit)
- **PDPL (UAE)**: Data residency options available (Azure OpenAI UAE, BYOK)
- **SOC 2**: Controls aligned with CC6/CC7 (access control, monitoring); formal audit pending

## Security Headers

Production responses include:
- `Strict-Transport-Security: max-age=31536000; includeSubDomains; preload`
- `Content-Security-Policy` (strict-dynamic for scripts)
- `X-Content-Type-Options: nosniff`
- `X-Frame-Options: DENY`
- `Referrer-Policy: strict-origin-when-cross-origin`

## Contact

- **Security inquiries**: `security@llmfusion.app`
- **General support**: `hello@llmfusion.app`
- **Emergency (production incident)**: Email + SMS to +971 XX XXX XXXX (on-call rotation)
