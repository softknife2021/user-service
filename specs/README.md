# specs/ — spec-driven proof

`plan.md` is what this service **should** do, in plain requirements. It's the input to spec-driven
proof: an agent reads it, runs the tagged template against the **running** service, and returns a
PROVEN / RED report card that can block a release.

```
you write plan.md  ─▶  agent picks the [template] per REQ, against the pinned endpoint
                   ─▶  runs it on the RUNNING service (ProofArc, over MCP)
                   ─▶  report card: ✅ PROVEN / ❌ RED, with request/response evidence
```

**Two layers, one install:**
- **Spec Kit / OpenSpec** (installed CLI in this repo) scaffolds the spec workflow — intent → spec → code.
- **ProofArc** (hosted, over MCP — nothing installed) proves the running app matches the spec.

**Templates** used here: `api-contract` · `input-validation` · `auth-conformance` · `perf-slo` · `security-baseline`.

> This service is a deliberately-imperfect demo target. Some requirements in `plan.md` are **expected to
> go RED** (no-TLD email accepted, duplicate username accepted). Those REDs are the point — they prove the
> proof layer catches real gaps between intent and the running build. Don't "fix" them.
