#!/usr/bin/env python3
"""
speckit_verify.py — the OpenSpec -> SoftKnife conformance loop for user-service.

Reads `.openspec/plan.md` (tagged REQ-IDs), turns each requirement into a SoftKnife
scenario, runs it against the live build, and prints a requirement -> evidence
coverage matrix.

  🟢 PROVEN  — the running build demonstrably meets the requirement
  🔴 CAUGHT  — SoftKnife proved a gap (requirement violated by the build today)
  ⚠  ERROR   — could not determine (infra/auth/timeout) — NOT a verdict on the app

Usage:
  export SOFTKNIFE_MCP_TOKEN=<bearer-jwt>     # or pass --mcp-json <path>
  python .openspec/speckit_verify.py                 # all requirements
  python .openspec/speckit_verify.py --quick          # skip slow cells (security + perf)
  python .openspec/speckit_verify.py --only REQ-API-CRUD,REQ-AUTH-USERS
  python .openspec/speckit_verify.py --list           # list requirements, run nothing
  python .openspec/speckit_verify.py --keep           # don't tear down created artifacts

Exit code = number of requirements NOT 🟢 PROVEN (a fully green matrix exits 0).
The bearer token is never hardcoded — it comes from $SOFTKNIFE_MCP_TOKEN or --mcp-json.
Refs: softknife2021/user-service#16, release-repo #461/#462.
"""
import argparse, json, os, sys, time, urllib.request, urllib.error

try: sys.stdout.reconfigure(encoding="utf-8")   # Windows consoles default to cp1251
except Exception: pass

MCP = "https://app.softknife.io/mcp"
# Cloudflare 1010-blocks the default Python-urllib UA; present a browser UA.
UA  = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
       "(KHTML, like Gecko) Chrome/124.0 Safari/537.36")
EPOCH = int(time.time())
_TOKEN = None   # resolved in main()

# ── MCP client ──────────────────────────────────────────────────────────────
def resolve_token(mcp_json):
    """Token from --mcp-json file, else $SOFTKNIFE_MCP_TOKEN. Never hardcoded."""
    if mcp_json:
        data = json.load(open(mcp_json))
        return data["mcpServers"]["softknife"]["headers"]["Authorization"].replace("Bearer ", "")
    tok = os.environ.get("SOFTKNIFE_MCP_TOKEN", "").replace("Bearer ", "").strip()
    if not tok:
        sys.exit("ERROR: set $SOFTKNIFE_MCP_TOKEN or pass --mcp-json <path> with the SoftKnife bearer JWT.")
    return tok

def rpc(method, params, timeout=240, retries=4):
    body = json.dumps({"jsonrpc": "2.0", "id": 1, "method": method, "params": params}).encode()
    last = None
    for attempt in range(retries):
        try:
            req = urllib.request.Request(MCP, data=body, method="POST", headers={
                "Authorization": f"Bearer {_TOKEN}", "Content-Type": "application/json",
                "Accept": "application/json, text/event-stream", "User-Agent": UA})
            raw = urllib.request.urlopen(req, timeout=timeout).read().decode()
            for ln in raw.splitlines():
                ln = ln.strip()
                if ln.startswith("data:"): ln = ln[5:].strip()
                if ln.startswith("{"): return json.loads(ln)
            return {}
        except urllib.error.HTTPError as e:
            try: return {"error": {"http": e.code, "body": e.read().decode()[:300]}}
            except Exception: return {"error": {"http": e.code}}
        except (urllib.error.URLError, OSError, TimeoutError) as e:
            last = e; time.sleep(2 * (attempt + 1))
    return {"error": {"network": str(last)}}

def call(name, args):
    r = rpc("tools/call", {"name": name, "arguments": args})
    if "error" in r: return {"_err": r["error"]}
    res = r.get("result", {})
    txt = "".join(c.get("text", "") for c in res.get("content", []) if c.get("type") == "text")
    if res.get("isError"): return {"_err": txt}
    try: return json.loads(txt)
    except Exception: return {"_text": txt}

def errored(r):
    return isinstance(r, dict) and "_err" in r

# ── verdicts ────────────────────────────────────────────────────────────────
PROVEN, CAUGHT, ERROR = "PROVEN", "CAUGHT", "ERROR"
MARK = {PROVEN: "🟢 PROVEN", CAUGHT: "🔴 CAUGHT", ERROR: "⚠  ERROR "}

class Result:
    def __init__(self, status, detail="", evidence=""):
        self.status, self.detail, self.evidence = status, detail, evidence

SCRATCH = {"scenarios": [], "perf": [], "scans": []}

def _fail_line(summary):
    for ln in (summary or "").splitlines():
        if "✗" in ln:
            return ln.strip()
    return (summary or "").splitlines()[0] if summary else ""

def run_api_yaml(ctx, yaml_text):
    """Create + execute a YAML API scenario; COMPLETED->PROVEN, FAILED->CAUGHT.

    The YAML always asserts the secure/correct response, so a passing scenario means
    the requirement holds and a failing one means SoftKnife caught the gap.
    """
    v = call("validate_scenario_yaml", {"yaml_text": yaml_text})
    if not (isinstance(v, dict) and v.get("valid")):
        return Result(ERROR, f"invalid scenario yaml: {json.dumps(v)[:160]}")
    c = call("create_scenario_from_yaml", {"yaml_text": yaml_text, "project": ctx["project"], "environment": ctx["environment"]})
    sid = c.get("id") if isinstance(c, dict) else None
    if not sid:
        return Result(ERROR, f"create_scenario_from_yaml failed: {json.dumps(c)[:160]}")
    SCRATCH["scenarios"].append(sid)
    ex = call("execute_scenario", {"scenario": sid, "environment": ctx["environment"],
                                   "base_url": ctx["base_url"], "allow_unauthenticated": True,
                                   "wait": True, "wait_timeout_seconds": 180, "summarize": True})
    if errored(ex) or not isinstance(ex, dict):
        return Result(ERROR, f"execute errored: {json.dumps(ex)[:160]}")
    status, summary, ev = ex.get("status"), ex.get("summary", ""), ex.get("scanUrl", "")
    if ex.get("timedOut"):
        return Result(ERROR, "execution timed out", ev)
    if status == "COMPLETED":
        return Result(PROVEN, (summary or "").splitlines()[-1].strip() if summary else "all steps passed", ev)
    if status == "FAILED":
        return Result(CAUGHT, _fail_line(summary), ev)
    return Result(ERROR, f"status={status}: {_fail_line(summary)}", ev)

# ── per-requirement scenario builders ───────────────────────────────────────
BUILDERS = {}
def builder(key, slow=False):
    def deco(fn): BUILDERS[key] = (fn, slow); return fn
    return deco

def _hooks():
    return 'hooks:\n  before:\n  - script: "suffix:randomString(8)"\n'

@builder("api_crud")
def b_crud(ctx, req):
    y = (f'---\nname: "speckit-crud-{EPOCH}"\nbaseUrl: "{{{{baseUrl}}}}"\n'
         f'appTag: "{ctx["app_tag"]}"\ncredentialTag: "{ctx["credential_tag"]}"\ntags: "speckit"\n' + _hooks() +
         'steps:\n'
         '- name: "Create"\n  method: "POST"\n  path: "/api/users"\n  body:\n'
         '    username: "sk_{{suffix}}"\n    email: "sk_{{suffix}}@example.com"\n'
         '    password: "secret123"\n    role: "USER"\n    active: true\n  expect:\n  - 201\n'
         '  extract:\n    uid: "$.id"\n'
         '- name: "Get"\n  method: "GET"\n  path: "/api/users/{{uid}}"\n  expect:\n  - 200\n'
         '- name: "Update"\n  method: "PUT"\n  path: "/api/users/{{uid}}"\n  body:\n'
         '    username: "sk_{{suffix}}"\n    email: "chg_{{suffix}}@example.com"\n'
         '    password: "secret123"\n    role: "USER"\n    active: true\n  expect:\n  - 200\n'
         '- name: "Delete"\n  method: "DELETE"\n  path: "/api/users/{{uid}}"\n  expect:\n  - 200\n  - 204\n'
         '- name: "Confirm404"\n  method: "GET"\n  path: "/api/users/{{uid}}"\n  expect:\n  - 404\n')
    return run_api_yaml(ctx, y)

@builder("api_dupemail")
def b_dup(ctx, req):
    dup = req.get("dup_status", "409")
    y = (f'---\nname: "speckit-dupemail-{EPOCH}"\nbaseUrl: "{{{{baseUrl}}}}"\n'
         f'appTag: "{ctx["app_tag"]}"\ncredentialTag: "{ctx["credential_tag"]}"\ntags: "speckit"\n' + _hooks() +
         'steps:\n'
         '- name: "CreateFirst"\n  method: "POST"\n  path: "/api/users"\n  body:\n'
         '    username: "dup_{{suffix}}_a"\n    email: "dup_{{suffix}}@example.com"\n'
         '    password: "secret123"\n    role: "USER"\n    active: true\n  expect:\n  - 201\n'
         '  extract:\n    uid: "$.id"\n'
         '- name: "CreateDuplicateEmail"\n  method: "POST"\n  path: "/api/users"\n  body:\n'
         '    username: "dup_{{suffix}}_b"\n    email: "dup_{{suffix}}@example.com"\n'
         f'    password: "secret123"\n    role: "USER"\n    active: true\n  expect:\n  - {dup}\n')
    return run_api_yaml(ctx, y)

@builder("auth_required")
def b_auth(ctx, req):
    ep = req.get("endpoint", "/api/users")
    y = (f'---\nname: "speckit-auth-{EPOCH}"\nbaseUrl: "{{{{baseUrl}}}}"\n'
         f'appTag: "{ctx["app_tag"]}"\ntags: "speckit"\n'
         'steps:\n'
         f'- name: "AnonymousList"\n  method: "GET"\n  path: "{ep}"\n  expect:\n  - 401\n  - 403\n')
    return run_api_yaml(ctx, y)

@builder("sec_input")
def b_sqli(ctx, req):
    y = (f'---\nname: "speckit-sqli-{EPOCH}"\nbaseUrl: "{{{{baseUrl}}}}"\n'
         f'appTag: "{ctx["app_tag"]}"\ncredentialTag: "{ctx["credential_tag"]}"\ntags: "speckit"\n' + _hooks() +
         'steps:\n'
         '- name: "SqlInjectionCreate"\n  method: "POST"\n  path: "/api/users"\n  body:\n'
         '    username: "admin\'\'; DROP TABLE users;--"\n    email: "x\'\' OR \'\'1\'\'=\'\'1"\n'
         '    password: "secret123"\n    role: "USER"\n    active: true\n  expect:\n  - 400\n')
    return run_api_yaml(ctx, y)

@builder("sec_baseline", slow=True)
def b_baseline(ctx, req):
    y = (f"name: speckit-baseline-{EPOCH}\n"
         f'target: {{ type: url, value: "{ctx["base_url"]}" }}\n'
         "actions:\n  - { action: SCAN, tool: ZAP, options: { mode: baseline, spiderMinutes: 1 } }\n"
         "gating: { maxCritical: 0, maxHigh: 0 }\n")
    c = call("create_security_scan", {"yaml_text": y, "project": ctx["project"], "environment": ctx["environment"]})
    sc = c.get("id") if isinstance(c, dict) else None
    if not sc:
        return Result(ERROR, f"create_security_scan failed: {json.dumps(c)[:160]}")
    SCRATCH["scans"].append(sc)
    run = call("run_security_scan", {"scan": sc, "environment": ctx["environment"], "run_immediately": True})
    rid = run.get("runId") if isinstance(run, dict) else None
    if not rid:
        return Result(ERROR, f"run_security_scan failed: {json.dumps(run)[:160]}")
    res, t0 = {}, time.time()
    while time.time() - t0 < 480:
        time.sleep(10)
        res = call("get_security_scan_result", {"run": rid})
        if isinstance(res, dict) and res.get("verdict") in ("PASS", "FAIL", "ERROR") \
                and res.get("jobsComplete") == res.get("jobsTotal"):
            break
    verdict = res.get("verdict") if isinstance(res, dict) else None
    counts = res.get("counts", {}) if isinstance(res, dict) else {}
    ev = res.get("scanUrl", "") if isinstance(res, dict) else ""
    if verdict == "PASS":
        return Result(PROVEN, f"no HIGH/CRITICAL (counts={counts})", ev)
    if verdict == "FAIL":
        return Result(CAUGHT, f"gate breached: {res.get('breached')} counts={counts}", ev)
    return Result(ERROR, f"verdict={verdict} jobs={res.get('jobsComplete')}/{res.get('jobsTotal')}", ev)

@builder("perf_list", slow=True)
def b_perf(ctx, req):
    p95 = int(req.get("p95_ms", 500)); err = int(req.get("max_error_rate", 0))
    y = (f'---\nname: "speckit-perf-src-{EPOCH}"\nbaseUrl: "{{{{baseUrl}}}}"\n'
         f'appTag: "{ctx["app_tag"]}"\ncredentialTag: "{ctx["credential_tag"]}"\ntags: "speckit"\n'
         'steps:\n- name: "ListUsers"\n  method: "GET"\n  path: "/api/users"\n  expect:\n  - 200\n')
    c = call("create_scenario_from_yaml", {"yaml_text": y, "project": ctx["project"], "environment": ctx["environment"]})
    sid = c.get("id") if isinstance(c, dict) else None
    if not sid:
        return Result(ERROR, f"perf source scenario failed: {json.dumps(c)[:160]}")
    SCRATCH["scenarios"].append(sid)
    cv = call("convert_api_to_performance_scenario", {"scenario": sid, "name": f"speckit-perf-{EPOCH}",
              "load_mode": "quick", "vus": 5, "duration": 10, "p95_threshold_ms": p95,
              "max_error_rate": err, "run_immediately": True})
    pid = cv.get("id") if isinstance(cv, dict) else None
    if not pid:
        return Result(ERROR, f"convert_api_to_performance_scenario failed: {json.dumps(cv)[:160]}")
    SCRATCH["perf"].append(pid)
    jid, summ = None, ""
    for _ in range(20):
        time.sleep(6)
        hist = call("get_performance_history", {"scenario": pid})
        jid = hist.get("jobId") if isinstance(hist, dict) else None
        if jid:
            summ = call("summarize_execution", {"execution_id": jid, "kind": "ui_job"}).get("_text", "")
            if "exitCode:" in summ and "PENDING" not in summ and "RUNNING" not in summ:
                break
    if not jid:
        return Result(ERROR, "no perf job produced")
    ok = "exitCode: 0" in summ and "ensurePassed" in summ and '"failedRequests":0' in summ.replace(" ", "")
    first = next((l.strip() for l in summ.splitlines() if "exitCode" in l or "p95" in l.lower()), summ[:120])
    if ok:
        return Result(PROVEN, f"p95<{p95}ms, 0 errors — {first}")
    return Result(CAUGHT, f"SLO breached (p95<{p95}ms / errRate {err}) — {first}")

# ── plan.md parser ──────────────────────────────────────────────────────────
def parse_plan(path):
    """Parse `## Config` key:value lines and `### REQ-ID` blocks of key:value lines."""
    cfg, reqs, cur, in_cfg = {}, [], None, False
    with open(path, encoding="utf-8") as f:
        for raw in f:
            s = raw.strip()
            if s.startswith("## "):
                in_cfg = (s[3:].strip().lower() == "config"); cur = None; continue
            if s.startswith("### "):
                in_cfg = False
                cur = {"id": s[4:].strip()}; reqs.append(cur); continue
            if ":" in s and not s.startswith("#"):
                k, v = s.split(":", 1); k, v = k.strip(), v.strip()
                if in_cfg: cfg[k] = v
                elif cur is not None: cur[k] = v
    return cfg, reqs

def teardown():
    for sid in SCRATCH["scenarios"]:
        call("delete_api_scenario", {"scenario": sid, "confirm": True})
    for pid in SCRATCH["perf"]:
        call("delete_performance_scenario", {"scenario": pid, "confirm": True})

def main():
    global _TOKEN
    here = os.path.dirname(__file__)
    ap = argparse.ArgumentParser()
    ap.add_argument("--plan", default=os.path.join(here, "plan.md"))
    ap.add_argument("--mcp-json", help="path to a file holding mcpServers.softknife.headers.Authorization")
    ap.add_argument("--only", help="comma-separated REQ-IDs")
    ap.add_argument("--quick", action="store_true", help="skip slow cells (security + perf)")
    ap.add_argument("--list", action="store_true")
    ap.add_argument("--keep", action="store_true", help="do not tear down created artifacts")
    a = ap.parse_args()

    cfg, reqs = parse_plan(a.plan)
    ctx = {"base_url": cfg.get("base_url", "http://user-service:8089"),
           "project": int(cfg.get("project", 2)), "environment": int(cfg.get("environment", 1)),
           "app_tag": cfg.get("app_tag", "user-service"), "credential_tag": cfg.get("credential_tag", "admin")}

    only = set(x.strip() for x in a.only.split(",")) if a.only else None
    sel = [r for r in reqs if not only or r["id"] in only]

    if a.list:
        print(f"Plan: {a.plan}   target {ctx['base_url']} (project {ctx['project']}/env {ctx['environment']})")
        for r in sel:
            fn = BUILDERS.get(r.get("verify"))
            print(f"  {r['id']:18} {'(slow)' if fn and fn[1] else '':7} {r.get('title','')}")
        return 0

    _TOKEN = resolve_token(a.mcp_json)
    print(f"=== speckit.verify — {len(sel)} requirements vs {ctx['base_url']} (epoch {EPOCH}) ===", flush=True)
    rows = []
    for r in sel:
        rid, vkey = r["id"], r.get("verify")
        entry = BUILDERS.get(vkey)
        if not entry:
            res = Result(ERROR, f"no builder for verify:{vkey}")
        elif a.quick and entry[1]:
            print(f"  [{rid}] skipped (--quick)", flush=True); continue
        else:
            print(f"  [{rid}] running ({vkey}) ...", flush=True)
            try:
                res = entry[0](ctx, r)
            except Exception as e:
                res = Result(ERROR, f"builder raised: {e}")
        rows.append((rid, r.get("type", ""), r.get("title", ""), res))
        print(f"  [{rid}] {MARK[res.status]}  {res.detail[:120]}", flush=True)

    if not a.keep:
        print("--- teardown ---", flush=True); teardown()

    np = sum(1 for *_, res in rows if res.status == PROVEN)
    nc = sum(1 for *_, res in rows if res.status == CAUGHT)
    ne = sum(1 for *_, res in rows if res.status == ERROR)

    print("\n================ COVERAGE MATRIX ================")
    print(f"| {'Requirement':18} | {'Type':11} | {'Status':10} | Evidence / detail")
    print(f"|{'-'*20}|{'-'*13}|{'-'*12}|{'-'*40}")
    for rid, typ, title, res in rows:
        print(f"| {rid:18} | {typ:11} | {MARK[res.status]} | {(res.evidence or res.detail)[:60]}")
    print(f"\n  {np} proven / {nc} caught / {ne} error   (of {len(rows)})")
    if nc: print("  🔴 caught = a real gap SoftKnife proved in the running build — fix, then re-verify to green.")
    print(f"\nTOTAL: {np}/{len(rows)} requirements PROVEN  (epoch {EPOCH})")
    return nc + ne

if __name__ == "__main__":
    sys.exit(main())
