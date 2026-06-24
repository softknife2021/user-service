# Constitution — user-service

Principles for spec-driven development of this service. Authored once, amended rarely.
Every change is judged against these; `/speckit.verify` is how we hold the line.

## 1. The spec is the contract
Behaviour the service promises lives in `.openspec/plan.md` as tagged `REQ-*`
requirements. If it isn't a requirement, it isn't a promise. New behaviour starts as
a requirement, not as code.

## 2. One requirement per change
We grow the spec one `REQ-ID` at a time (one per commit) and prove each before moving
on. No big-bang. The commit message tells the story — `green` when the build already
satisfies it, `caught` when SoftKnife found a gap we then close.

## 3. Proof over assertion
A requirement is "done" only when SoftKnife has run the live build and produced
evidence: a scenario verdict, a scan result, or a performance SLO. "It should work"
is not done. 🟢 PROVEN / 🔴 CAUGHT, never "probably".

## 4. Security and validation are requirements, not afterthoughts
Auth on protected endpoints, input validation, and a clean baseline scan are
first-class `REQ-*` items verified on every loop — same status as functional CRUD.

## 5. Honest red
A 🔴 CAUGHT result is a feature, not a failure: it means the spec caught a real gap
in the running build. We fix the build (or amend the spec deliberately) and re-verify
to green. We never weaken an assertion just to make it pass.

## Stack (context for reviewers)
Spring Boot 2.7 · Java 17 · Spring Security + JWT (`/auth/login`) · Bean Validation ·
springdoc OpenAPI (`/v3/api-docs`). Verification layer: SoftKnife MCP.
