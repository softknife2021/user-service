# /speckit.verify

Prove the running `user-service` build against the spec in `.openspec/plan.md`.

## What it does
For each `REQ-*` requirement in `plan.md`, generate a SoftKnife scenario, run it
against the live build (`user-service:8089`), and print a requirement → evidence
coverage matrix:

- 🟢 **PROVEN** — the build demonstrably meets the requirement
- 🔴 **CAUGHT** — SoftKnife proved a gap (requirement violated by the build today)
- ⚠ **ERROR** — could not determine (infra/auth/timeout)

## Invocation
```
python .openspec/speckit_verify.py [--quick] [--only REQ-ID,...] [--list] [--keep]
```

## Preconditions
- `SOFTKNIFE_MCP_TOKEN` env var set to a SoftKnife bearer JWT (or pass
  `--mcp-json <path>` to a file holding `mcpServers.softknife.headers.Authorization`).
- The build reachable at the `base_url` declared in `plan.md` (SoftKnife project 2 /
  environment 1, appTag `user-service`, credential `admin`).

## Exit code
Number of requirements **not** 🟢 PROVEN — a fully green matrix exits `0`.
