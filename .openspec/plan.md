# user-service — OpenSpec → SoftKnife Conformance Plan

Tagged requirements for `user-service`. `/speckit.verify` (`.openspec/speckit_verify.py`)
turns each `REQ-ID` into a live SoftKnife scenario, runs it against the build, and
reports 🟢 PROVEN / 🔴 CAUGHT. One requirement is added per commit — see the
constitution (§2). Companion to user-service#16, release-repo #461/#462.

## Config
base_url: http://user-service:8089
project: 2
environment: 1
app_tag: user-service
credential_tag: admin

## Requirements

### REQ-API-CRUD
title: CRUD happy path (create -> get -> update -> delete -> 404)
type: api
verify: api_crud
acceptance: POST creates (201, returns id); GET returns it (200); PUT updates (200);
  DELETE removes it (200/204); GET on the deleted id returns 404.

### REQ-API-DUPEMAIL
title: Reject a second user with a duplicate email (409)
type: api
verify: api_dupemail
dup_status: 409
acceptance: creating a user, then POSTing another user with the same email returns
  409 Conflict. CAUGHT today — the build accepts the duplicate with 201.

### REQ-AUTH-USERS
title: Authentication required on /api/users (401/403 when anonymous)
type: api
verify: auth_required
endpoint: /api/users
acceptance: GET /api/users without a bearer token returns 401 or 403.

### REQ-SEC-INPUT
title: Reject SQL-injection-pattern input on user creation (400)
type: api
verify: sec_input
acceptance: POST /api/users with SQLi-pattern username/email is rejected with 400
  (Bean Validation). Proven green on the live build.

### REQ-SEC-BASELINE
title: Baseline security scan finds no HIGH/CRITICAL
type: security
verify: sec_baseline
acceptance: a ZAP baseline scan of the build, gated at maxCritical:0 / maxHigh:0,
  returns verdict PASS.

### REQ-PERF-LIST
title: GET /api/users under load — p95 < 500ms, 0% errors
type: performance
verify: perf_list
p95_ms: 500
max_error_rate: 0
acceptance: a quick load test of GET /api/users holds p95 < 500ms with 0% errors.
