# Plan — user-service (spec-driven proof)

What the running service **should** do, in plain requirements. ProofArc reads this, runs the tagged
template against the **running** app, and returns a PROVEN/RED report card. Endpoints are **pinned**
(named explicitly) so nothing is inferred.

**App:** user-service · **Base URL:** `http://user-service:8089` (OpenAPI `/v3/api-docs`)
**Auth:** BEARER — `POST /auth/login`, token at `$.accessToken`, credential tag `admin`

> Note: user-service is a deliberately-imperfect demo target. Several requirements below are
> **expected to go RED** — those REDs are the *evidence that ProofArc catches real gaps*, not bugs to fix.

---

## API contract

- **REQ-USER-CRUD** `[api-contract]` on `POST/GET/PUT/DELETE /api/users`
  — full lifecycle holds: create (201) → get (200) → update (200) → delete (200) → get-deleted (404).

- **REQ-ROLE-ENUM** `[input-validation]` on `POST /api/users` field `role`
  — role must be one of `USER, ADMIN`; anything else is rejected (400). *(Expected: PROVEN.)*

- **REQ-PASSWORD-MIN** `[input-validation]` on `POST /api/users` field `password`
  — passwords shorter than 6 chars are rejected (400). *(Expected: PROVEN.)*

## Email validation (data-driven — see data provider below)

- **REQ-EMAIL-REJECT** `[input-validation]` on `POST /api/users` field `email`
  — malformed emails are rejected (400), not stored. Proven data-driven, one row per bad email.
  *(Expected: mostly PROVEN, with one RED — see the gap below.)*

## Known spec↔build gaps (expected RED — this is the demo)

- **REQ-EMAIL-TLD** `[input-validation]` on `POST /api/users` field `email`
  — an address with no TLD (`user@domain`) must be rejected (400).
  **Expected RED:** the build returns **201** — no-TLD emails are accepted.

- **REQ-USERNAME-UNIQUE** `[api-contract]` on `POST /api/users` field `username`
  — a duplicate username must be rejected (409/400).
  **Expected RED:** the build returns **201** — duplicate usernames are accepted.

## Auth

- **REQ-AUTH-USERS** `[auth-conformance]` on `GET /api/users`
  — every `/api/users` endpoint requires a valid bearer token; an unauthenticated request returns 401/403.

## Non-functional

- **REQ-LIST-PERF** `[perf-slo]` on `GET /api/users`
  — under light load (5 VUs / 20s), p95 < 100ms and error-rate 0%.

- **REQ-SEC-BASELINE** `[security-baseline]` on the service
  — no HIGH/CRITICAL findings from a baseline scan.

---

## Data provider — invalid-emails (JSON)

The `email` slot is the **injected value under test**; username/password/role are held valid so email is
the only variable. Bound to a create-user scenario asserting `400` (rejection = pass). A row that is
**not** rejected fails — surfacing the gap.

```yaml
name:        invalid-emails
version:     v1.0
description: Malformed emails that POST /api/users must reject (400). Every non-rejected row fails.
injected:    email
rows:
  - { username: "e1", email: "not-an-email", password: "secret1", role: "USER" }   # no @        → 400
  - { username: "e2", email: "foo@",         password: "secret1", role: "USER" }   # no domain   → 400
  - { username: "e3", email: "@example.com", password: "secret1", role: "USER" }   # no local    → 400
  - { username: "e4", email: "a@@b.com",     password: "secret1", role: "USER" }   # double @    → 400
  - { username: "e5", email: "a b@c.com",    password: "secret1", role: "USER" }   # space       → 400
  - { username: "e6", email: "a@b..com",     password: "secret1", role: "USER" }   # dot-dot     → 400
  - { username: "e7", email: "",             password: "secret1", role: "USER" }   # empty       → 400
  - { username: "e8", email: "plain.text",   password: "secret1", role: "USER" }   # no @        → 400
  - { username: "e9", email: "user@domain",  password: "secret1", role: "USER" }   # NO TLD → app returns 201 = RED
```

**Expected report card:** 8/9 rejected ✅, `user@domain` → 201 ❌ RED (no-TLD accepted). *(Each pattern
was verified individually against the running service, and the data-driven runner was verified to execute
rows 1:1 with real per-row verdicts — #535, 2026-07-17. This exact 9-row set is the canonical form to run.)*

---

## How to run it

Prereqs: ProofArc reachable, this service running, an environment with target `user-service` + credential `admin`.

1. **Author the assert-400 scenario** — `create_api_scenario`, one step: `POST /api/users`,
   body `{"username":"{{username}}","email":"{{email}}","password":"{{password}}","role":"{{role}}"}`, `expectedStatusCodes:[400]`.
2. **Create the data provider** — `create_data_driven_set(scenario=<id>, name="invalid-emails", version="v1.0", rows=<above>)`.
3. **Run** — `run_data_driven(name="invalid-emails", version="v1.0", environment=<id>, credential_tag="admin")`.
4. **Read per-row verdicts** — `get_data_driven_execution(execution=<id>)` → `passedEntries/failedEntries`; the failed entry names the offending email.

*(Gotchas: `version` must be `v1.0` form; `requestBody` is a JSON string; `expectedStatusCodes` can't be a `{{var}}` — so valid rows need a separate 201-scenario.)*
