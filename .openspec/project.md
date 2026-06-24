# OpenSpec → SoftKnife pilot — user-service

This directory is the spec-driven-development surface for `user-service`. It pairs
[OpenSpec](https://github.com/Fission-AI/OpenSpec)-style requirements with
[Spec Kit](https://github.com/github/spec-kit)-style `/speckit.*` commands, and uses
the **SoftKnife** MCP as the verification layer that proves the running build meets
the spec.

## Layout

| File | Role |
|------|------|
| `constitution.md` | Project principles — the rules every change is judged against. |
| `plan.md` | The tagged `REQ-*` requirements + SoftKnife config. Grows one requirement per commit. |
| `commands/speckit.verify.md` | Definition of the `/speckit.verify` command. |
| `speckit_verify.py` | The verifier: reads `plan.md`, runs a SoftKnife scenario per requirement, prints the coverage matrix. |

## The loop

```
add a REQ-ID to plan.md  →  implement (if needed)  →  /speckit.verify  →  🔴/🟢  →  fix  →  commit
```

## Run

```
export SOFTKNIFE_MCP_TOKEN=<bearer-jwt>      # never commit the token
python .openspec/speckit_verify.py           # full matrix
python .openspec/speckit_verify.py --quick   # API only (skip security + perf)
```

Companion to softknife2021/user-service#16 and release-repo #461/#462.
Reference PoC: `mcp-regression` → `mpc-project-app-env-creds/scripts/speckit-poc/`.
