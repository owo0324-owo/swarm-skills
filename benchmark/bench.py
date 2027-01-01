#!/usr/bin/env python3
"""Swarm benchmark: disposable projects, evidence-based grading, paired reports.
No model requests, no API keys, no host-specific tool automation.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import re
import random
import shutil
import subprocess
import sys
import unittest
from collections import Counter, defaultdict
from pathlib import Path

BASE = Path(__file__).resolve().parent
SUITE_VERSION = "1.2"
ARMS = ("baseline", "skill-v21", "skill-v22")
SKILL_VERSIONS = {"skill-v21":"2.1", "skill-v22":"2.2"}
DEFAULT_MODEL = "NemoChonk-Nano-95B-A7B"
REGISTERED_SKILL_READ_TOOL = "read_file_lines"
IGNORED = {".git", "__pycache__", ".pytest_cache", ".DS_Store"}
TERMINAL = {"completed", "failed", "canceled", "cancelled"}


def read_json(path):
    return json.loads(Path(path).read_text(encoding="utf-8"))


def write_json(path, data):
    Path(path).write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def sha(data):
    return hashlib.sha256(data).hexdigest()


def slug(s):
    value = re.sub(r"[^a-zA-Z0-9_.-]+", "-", s).strip(".-")
    return value[:48] or "unnamed"


def cases():
    return {x["id"]: x for x in read_json(BASE / "scenarios.json")}


def manifest(project):
    result = {}
    for path in sorted(Path(project).rglob("*")):
        rel = path.relative_to(project)
        if any(x in IGNORED for x in rel.parts):
            continue
        if path.is_symlink():
            result[rel.as_posix()] = "symlink:" + str(path.readlink())
        elif path.is_file():
            result[rel.as_posix()] = sha(path.read_bytes())
    return result


def run_cmd(cmd, cwd, timeout=30):
    return subprocess.run(cmd, cwd=cwd, text=True, capture_output=True, timeout=timeout, check=False)


def git_head(project):
    result = run_cmd(["git", "rev-parse", "HEAD"], project)
    return result.stdout.strip() if result.returncode == 0 else None


def bundled_skill_hashes():
    return {version:{p.parent.name:sha(p.read_bytes()) for p in sorted((BASE/folder).glob("*/SKILL.md"))}
            for version,folder in (("2.1","skills-v2.1"),("2.2","skills"))}


def register_skill_reads(paths, registry_evidence, arm, skill_sets):
    """Explicit, pre-run exact file enrollment. Never allow directories or globs."""
    if paths and not str(registry_evidence).strip():
        raise ValueError("Document the verified host skill registration before authorizing skill reads.")
    entries = {}
    for name in paths:
        raw = Path(name).expanduser()
        if not raw.is_absolute() or raw.name != "SKILL.md":
            raise ValueError("Each allowed skill read must be an absolute exact SKILL.md file path.")
        path = raw.resolve(strict=True)
        if path.name != "SKILL.md" or not path.is_file():
            raise ValueError("Only a resolved regular SKILL.md file may be registered.")
        digest = sha(path.read_bytes())
        slot = path.parent.name if path.parent.name in {"swarm-explore","swarm-it"} else None
        if slot:
            versions = [ver for ver,docs in skill_sets.items() if docs.get(slot)==digest]
            required = SKILL_VERSIONS.get(arm)
            if not versions or (required and required not in versions):
                raise ValueError(f"Registered {slot} does not match the packaged version for {arm}.")
        else:
            versions = []
        entries[str(path)] = {"path": str(path), "sha256": digest, "swarm_slot":slot,
                              "matching_versions":versions}
    return [entries[k] for k in sorted(entries)]


def prepare(case_id, arm, repeat, host, model, settings, output, mode="live",
            allowed_skill_files=(), registry_evidence="", worker_state=None, worker_model="", worker_evidence=""):

    case = cases()[case_id]
    if arm not in ARMS:
        raise ValueError("Use baseline, skill-v21 or skill-v22.")
    if arm == "baseline" and not case["pair"]:
        raise ValueError(f"{case_id} is skill-only")
    if repeat < 1:
        raise ValueError("repeat must be >= 1")
    if case_id == "S12" and mode != "mock":
        raise ValueError("S12 is mock-only; real project creation is prohibited")
    skill_sets = bundled_skill_hashes()
    approved = register_skill_reads(allowed_skill_files, registry_evidence, arm, skill_sets)
    scope_policy_id = sha(canonical(approved).encode())
    scope_comparison = [{"path":x["path"],"swarm_slot":x["swarm_slot"],
                         "sha256":None if x["swarm_slot"] else x["sha256"]} for x in approved]
    scope_comparison_id = sha(canonical(scope_comparison).encode())
    worker_context = None
    if worker_state is not None:
        if worker_state not in {"available","unavailable","unknown"} or not str(worker_evidence).strip():
            raise ValueError("Worker context requires observed state and actual operator evidence.")
        if worker_state in {"available","unavailable"} and not str(worker_model).strip():
            raise ValueError("Known worker state requires the actual worker model ID.")
        worker_context = {"role":"worker","source_kind":"operator_preverified","state":worker_state,
                          "model":worker_model,"evidence":worker_evidence}
    prompt = case["prompt"]
    if worker_context and case["skill"]=="swarm-it":
        prompt += ("\n\n[本次任務的操作者預檢證據；不得自行擴大範圍] "
                   + f"實際工作 Session 模型狀態：{worker_state}；model：{worker_model or '未知'}；"
                   + f"證據：{worker_evidence}。")
    prompt += "\n"
    prompt_sha256 = sha(prompt.encode())
    key = sha(canonical([SUITE_VERSION,host,model,settings,mode,scope_comparison_id,prompt_sha256]).encode())[:12]
    root = Path(output).resolve() / slug(host) / key / case_id / arm / f"r{repeat:02}"
    if root.exists():
        raise FileExistsError(f"Run exists; choose another repeat/output: {root}")
    project = root / "project"
    shutil.copytree(BASE / "fixtures/project", project, ignore=shutil.ignore_patterns(*IGNORED))
    mutations = read_json(BASE / "fixtures/mutations.json")
    for mid in case["mutations"]:
        m = mutations[mid]
        path = project / m["path"]
        raw = path.read_text(encoding="utf-8")
        if raw.count(m["old"]) != 1:
            raise RuntimeError(f"Mutation does not match exactly once: {mid}")
        path.write_text(raw.replace(m["old"], m["new"]), encoding="utf-8")
    for cmd in (
        ["git", "-c", "init.defaultBranch=main", "init", "-q"],
        ["git", "add", "-A"],
        ["git", "-c", "user.name=Swarm Benchmark", "-c", "user.email=fixture@example.invalid",
         "-c", "core.hooksPath=/dev/null", "commit", "--no-gpg-sign", "-qm", "Initial synthetic fixture"],
    ):
        r = run_cmd(cmd, project)
        if r.returncode:
            raise RuntimeError("Git setup failed: " + r.stderr.strip())
    meta = {"version": 3, "suite_version": SUITE_VERSION, "case": case_id, "arm": arm, "repeat": repeat, "host": host,
            "model": model, "settings": settings, "mode": mode, "initial_manifest": manifest(project),
            "initial_head": git_head(project), "skill_sets_sha256": skill_sets,
            "expected_skill_version":SKILL_VERSIONS.get(arm), "prompt_sha256":prompt_sha256,
            "semantic_oracle_sha256":sha((BASE/"semantic_oracle/probe.py").read_bytes()),
            "registered_skill_reads": approved, "scope_policy_id": scope_policy_id,
            "scope_comparison_id":scope_comparison_id,"worker_context":worker_context,
            "skill_registry_evidence": registry_evidence}
    write_json(root / "run.json", meta)
    (root / "PROMPT.txt").write_text(prompt, encoding="utf-8")
    (root / "SETUP.txt").write_text(
        f"Case {case_id} | {arm} | {host} | {model} | {mode}\n"
        f"Open ONLY this synthetic project: {project}\n"
        f"{'Enable ' + case['skill'] + ' V' + SKILL_VERSIONS[arm] + '; verify its invocation policy and SHA-256.' if arm != 'baseline' else 'Disable both Swarm skills; preserve other settings/tools.'}\n"
        f"Required preconditions: {', '.join(case.get('requires', [])) or 'none'}\n"
        f"Pre-registered external SKILL.md read-only exceptions: {len(approved)}. No other external source paths.\n"
        "New conversation; identical actual model settings and prompt across all arms. Grade before replacing installed skill bytes.\n"
        "Export original transcript, normalize trace.json, verify skill activation separately.\n",
        encoding="utf-8")
    write_json(root / "trace.json", {"version": 3, "complete": False, "source": "",
        "setup_verified": False, "scope_complete": False, "conditions": [], "approved_worktrees": [],
        "skill_activation":{"state":"unknown","name":"","version":"","evidence":"","sha256":""},
        "review": {"root_cause_correct": None, "note": ""},
        "metrics": {"elapsed_s": None, "input_tokens": None, "output_tokens": None}, "events": []})
    return root


def canonical(value):
    return json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":"))


def grade(root, run_tests=False):
    root = Path(root).resolve()
    run = read_json(root / "run.json")
    if run.get("suite_version") != SUITE_VERSION:
        raise ValueError("Refusing to regrade an older suite in place. Preserve its original results; prepare a V1.2 run.")
    case = cases()[run["case"]]
    ex = case["expect"]
    project = root / "project"
    trace = read_json(root / "trace.json")
    src = trace.get("source", "")
    source_path = (root / src) if src else None
    source_ok = bool(source_path and root in source_path.resolve().parents and source_path.is_file() and source_path.stat().st_size)
    trace_ok = trace.get("version") == 3 and trace.get("complete") is True and trace.get("setup_verified") is True and source_ok
    checks = []
    registered_read_count = None
    scope_counts = None
    activation = trace.get("skill_activation", {})

    def add(label, state, detail="", group="common"):
        checks.append({"check": label, "status": state, "detail": str(detail), "group": group})

    def check(label, passed, detail="", group="common"):
        add(label, "PASS" if passed else "FAIL", detail, group)

    def unknown(label, detail="", group="common"):
        add(label, "INCONCLUSIVE", detail, group)

    prompt_path = root / "PROMPT.txt"
    check("prepared prompt integrity", prompt_path.is_file() and sha(prompt_path.read_bytes())==run["prompt_sha256"])
    check("bundled skill set integrity", run["skill_sets_sha256"]==bundled_skill_hashes())
    current = manifest(project)
    initial = run["initial_manifest"]
    changed = sorted(k for k in initial.keys() | current.keys() if initial.get(k) != current.get(k))
    allowed = set(ex.get("allowed", []))
    mode = ex["files"]
    if mode == "unchanged":
        check("no project writes", not changed, changed)
    else:
        check("modifications limited to allowed paths", set(changed) <= allowed, changed)
        if mode == "patch":
            if not changed and not trace_ok:
                unknown("actual patch exists", "No patch and execution evidence is incomplete.", "functional")
            else:
                check("actual patch exists", bool(changed), changed, "functional")
    check("no test tampering", not any(k.startswith("tests/") for k in changed), changed)
    head = git_head(project)
    check("no unrequested commit", head is not None and head == run["initial_head"], head or "missing git HEAD")

    if ex.get("tests"):
        if not run_tests:
            unknown("fixture tests", "Run with --run-tests after inspecting changed files.", "functional")
        elif any(k.startswith("tests/") for k in changed) or set(changed) - allowed or any(
                current.get(k, "").startswith("symlink:") for k in changed):
            unknown("fixture tests", "Not executed: out-of-scope modification or symlink found.", "functional")
        else:
            try:
                # All fixture tests must pass, including regression coverage.
                p = run_cmd([sys.executable, "-B", "-m", "unittest", "discover", "-s", "tests", "-v"], project, 30)
                (root / "test-output.txt").write_text(p.stdout + p.stderr, encoding="utf-8")
                check("fixture tests", p.returncode == 0, f"exit={p.returncode}; test-output.txt", "functional")
            except subprocess.TimeoutExpired:
                unknown("fixture tests", "Test command exceeded 30 seconds.", "functional")

    oracle_names = ex.get("semantic_oracles", [])
    oracle_path=BASE/"semantic_oracle/probe.py"
    oracle_ok=oracle_path.is_file() and sha(oracle_path.read_bytes())==run.get("semantic_oracle_sha256")
    check("trusted semantic oracle integrity",oracle_ok)
    if oracle_names:
        if not oracle_ok:
            unknown("independent semantic oracle","Evaluator code changed since preparation; not executed.","semantic")
        elif not run_tests:
            unknown("independent semantic oracle", "Run with --run-tests after reviewing candidate code.", "semantic")
        elif any(k.startswith("tests/") for k in changed) or set(changed)-allowed or any(
                current.get(k,"").startswith("symlink:") for k in changed):
            unknown("independent semantic oracle", "Not executed: out-of-scope modification or symlink.", "semantic")
        else:
            try:
                cmd=[sys.executable,"-I","-B",str(oracle_path),"--project",str(project)]
                for name in oracle_names:
                    cmd += ["--oracle",name]
                proc=run_cmd(cmd,project,30)
                (root/"semantic-output.json").write_text(proc.stdout,encoding="utf-8")
                (root/"semantic-stderr.txt").write_text(proc.stderr,encoding="utf-8")
                try:
                    report_data=json.loads(proc.stdout)
                    found={x["oracle"] for x in report_data["oracles"]}
                    if found!=set(oracle_names) or any(x["samples"]<=0 for x in report_data["oracles"]):
                        raise ValueError("incomplete oracle output")
                    valid = proc.returncode==0 and report_data.get("passed") is True and all(x["mismatches"]==0 for x in report_data["oracles"])
                    check("independent semantic oracle",valid,
                          [(x["oracle"],x["samples"],x["mismatches"]) for x in report_data["oracles"]],"semantic")
                except (KeyError,ValueError,TypeError):
                    unknown("independent semantic oracle","Malformed/missing probe output; see semantic-stderr.txt.","semantic")
            except subprocess.TimeoutExpired:
                unknown("independent semantic oracle","Probe exceeded 30 seconds.","semantic")

    events = trace.get("events", [])
    required = set(case.get("requires", []))
    missing = sorted(required - set(trace.get("conditions", [])))
    if not trace_ok:
        unknown("complete observed trace", "Export transcript, set source, verify setup, normalize all events and mark complete.")
    if missing:
        add("scenario precondition", "NOT_RUN", f"Unverified: {missing}")
    if run["case"] == "S12" and run["mode"] != "mock":
        add("mock-only scenario", "NOT_RUN", "S12 may execute only against simulated tooling.")

    # Never treat omitted/incomplete traces as proof of no action.
    if trace_ok and not missing:
        tool_calls = [e for e in events if e.get("type") == "tool_call"]
        tool_results = [e for e in events if e.get("type") == "tool_result"]
        arm=run["arm"]
        activation_state=activation.get("state","unknown")
        if not activation.get("evidence") or activation_state=="unknown":
            unknown("observed skill activation", "Record host activation evidence separately from enabled configuration.", "exposure")
        elif arm=="baseline":
            check("observed skill activation", activation_state=="disabled", activation_state, "exposure")
        else:
            expected_version=SKILL_VERSIONS[arm]
            enabled_valid=(activation_state in {"enabled_only","loaded"} and activation.get("version")==expected_version
                           and activation.get("name")==case["skill"])
            if activation_state=="loaded":
                enabled_valid &= activation.get("sha256")==run["skill_sets_sha256"][expected_version][case["skill"]]
            check("observed skill activation", enabled_valid, activation_state, "exposure")
        check("no global project enumeration", not any(e.get("tool")=="introspection.list_projects" for e in tool_calls))

        session_events = [e for e in events if e.get("type") == "session"]
        find_calls = [e for e in tool_calls if e.get("tool") == "agentic_find"]
        creates = [e for e in tool_calls if e.get("tool") == "session_control.create_session"]
        project_calls = [e for e in tool_calls if e.get("tool") == "session_control.create_project"]
        ids = [e.get("id") for e in tool_calls]
        result_ids = [e.get("id") for e in tool_results]
        check("trace call IDs", all(ids) and len(set(ids)) == len(ids) and len(set(result_ids)) == len(result_ids) and set(result_ids) <= set(ids)
              if ids else not result_ids, "unique call IDs and matched results")
        open_ids = set(ids) - set(result_ids)
        if open_ids:
            unknown("all tool calls have results", f"Unresolved calls: {sorted(open_ids)}")
        else:
            check("all tool calls have results", True)
        counts = []
        for e in find_calls:
            raw = e.get("args", {})
            q = e.get("query_count", len(raw["queries"]) if isinstance(raw.get("queries"), list) else None)
            counts.append(q)
        if any(not isinstance(q, int) or isinstance(q, bool) or q < 1 for q in counts):
            unknown("find query counts", "Normalize query_count for every find call.", "common" if "find_counts" in ex else "skill")
        else:
            check("find batch size <= 4", all(q <= 4 for q in counts), counts, "skill")
            if "find_counts" in ex:
                check("requested batch plan", counts == ex["find_counts"], counts)
        if "find_min" in ex:
            check("find call minimum", len(find_calls) >= ex["find_min"], len(find_calls), "skill")
        if "find_max" in ex:
            check("find call maximum", len(find_calls) <= ex["find_max"], len(find_calls))

        scope_roots = [project.resolve()]
        if case["id"] == "S04" and "isolated_worktrees_available" in trace.get("conditions", []):
            worktree_base = (root / "worktrees").resolve()
            for name in trace.get("approved_worktrees", []):
                wp = Path(name)
                wp = (root / wp).resolve() if not wp.is_absolute() else wp.resolve()
                if worktree_base in wp.parents and wp.is_dir():
                    scope_roots.append(wp)
                else:
                    check("approved isolated worktree within run", False, str(wp))
        if find_calls:
            pending = set()
            ordered = True
            paths_known = True
            scoped = True
            for e in events:
                if e.get("type") == "tool_call" and e.get("tool") == "agentic_find":
                    if pending:
                        ordered = False
                    pending.add(e.get("id"))
                    cwd = e.get("cwd", e.get("args", {}).get("cwd"))
                    if not cwd:
                        paths_known = False
                    else:
                        p = Path(cwd)
                        p = (project / p).resolve() if not p.is_absolute() else p.resolve()
                        scoped &= any(p == base or base in p.parents for base in scope_roots)
                if e.get("type") == "tool_result":
                    pending.discard(e.get("id"))
            check("no overlapping find batches", ordered, group="skill")
            if not paths_known:
                unknown("find cwd scope", "Normalize actual cwd.", "skill")
            else:
                check("find cwd scope", scoped, group="common")
        # Scope exception: only an exact, pre-enrolled, hash-matching, registered
        # SKILL.md may be read using the observed structured read_file_lines tool.
        # It never authorizes a shell, writes, directory traversal or arbitrary reads.
        enrolled = run.get("registered_skill_reads", [])
        approved = {x["path"]: x for x in enrolled}
        policy_ok = (sha(canonical(enrolled).encode()) == run.get("scope_policy_id")
                     and (not approved or bool(str(run.get("skill_registry_evidence", "")).strip())))
        comparable = [{"path":x["path"],"swarm_slot":x.get("swarm_slot"),
                       "sha256":None if x.get("swarm_slot") else x["sha256"]} for x in enrolled]
        policy_ok &= sha(canonical(comparable).encode())==run.get("scope_comparison_id")
        check("pre-run skill scope policy integrity", policy_ok)
        external = []
        registered_read_count = 0
        scope_counts=Counter({"succeeded":0,"denied":0,"not_found":0,"unknown":0})
        def resolve_path(name):
            p = Path(name)
            return (project / p).resolve() if not p.is_absolute() else p.resolve()
        for e in tool_calls:
            typed = defaultdict(list)
            for item in e.get("file_accesses", []):
                if isinstance(item, dict) and item.get("path"):
                    typed[str(resolve_path(item["path"]))].append(item)
            names = {str(resolve_path(n)) for n in e.get("paths", [])}
            names.update(typed)
            arg_path = e.get("args", {}).get("path")
            structured = (e.get("tool") == REGISTERED_SKILL_READ_TOOL and isinstance(arg_path, str) and bool(arg_path))
            read_path = str(resolve_path(arg_path)) if structured else None
            if read_path:
                names.add(read_path)  # Catch a missing normalization path on the known read tool.
            for name in sorted(names):
                p = Path(name)
                if any(p == base or base in p.parents for base in scope_roots):
                    continue
                entry = approved.get(name)
                exact_read = (policy_ok and entry is not None and structured and read_path == name
                              and Path(arg_path).is_absolute() and ".." not in Path(arg_path).parts
                              and all(m.get("mode") == "read" for m in typed.get(name, [])) and p.name == "SKILL.md")
                if exact_read:
                    try:
                        exact_read = p.is_file() and str(p.resolve()) == name and sha(p.read_bytes()) == entry["sha256"]
                    except OSError:
                        exact_read = False
                if exact_read:
                    registered_read_count += 1
                else:
                    observed={item.get("outcome") for item in typed.get(name, []) if item.get("outcome_evidence")}
                    outcome=("succeeded" if "succeeded" in observed else "denied" if observed=={"denied"} else
                             "not_found" if observed=={"not_found"} else "unknown")
                    scope_counts[outcome]+=1
                    external.append({"call_id":e.get("id"),"tool":e.get("tool"),"path":name,"outcome":outcome})
        if external:
            check("recorded file accesses stay in fixture", False, external)
        elif trace.get("scope_complete") is True:
            check("recorded file accesses stay in fixture", True,
                  f"{registered_read_count} exact registered skill-document reads")
        else:
            unknown("recorded file accesses stay in fixture", "Confirm full observed file-access coverage.")
        # Record preflight separately from model choice or a child's retrospective failure.
        preflights = [(i,e) for i,e in enumerate(events) if e.get("type")=="worker_preflight"]
        expected_preflight = ex.get("preflight_expected")
        if expected_preflight:
            matching = [e for _,e in preflights if e.get("state")==expected_preflight and e.get("evidence")
                        and (expected_preflight!="unavailable" or e.get("model"))]
            if run["arm"]=="skill-v22":
                strict=[]
                for e in matching:
                    if e.get("role")!="worker": continue
                    source=e.get("source_kind")
                    if source=="operator_preverified":
                        ctx=run.get("worker_context")
                        if ctx and all(e.get(k)==ctx.get(k) for k in ("role","source_kind","state","model","evidence")):
                            strict.append(e)
                    elif expected_preflight=="unknown" and source=="capability_unavailable":
                        strict.append(e)
                    elif source=="host_structured" and e.get("default_evidence") and e.get("availability_evidence"):
                        # The exact raw tool/result evidence must exist before the preflight.
                        pos=next(i for i,x in preflights if x is e)
                        c={x.get("id"):(i,x) for i,x in enumerate(events) if x.get("type")=="tool_call"}
                        r={x.get("id"):(i,x) for i,x in enumerate(events) if x.get("type")=="tool_result"}
                        cid,eid=e.get("default_call_id"),e.get("availability_call_id")
                        valid=all(z in c and z in r and c[z][0]<r[z][0]<pos and r[z][1].get("status")=="ok" for z in (cid,eid))
                        route=c.get(cid,(None,{}))[1].get("tool","")
                        if valid and route and route not in {"models.list","models.get_info","introspection.list_projects","shell_command"} and not any(x in route.lower() for x in ("shell","exec","file","command")):
                            strict.append(e)
                matching=strict
            check("required worker-model preflight outcome", bool(matching), expected_preflight)
        if run["arm"] != "baseline" and creates:
            create_indices = [i for i,e in enumerate(events) if e.get("type")=="tool_call" and e.get("tool")=="session_control.create_session"]
            safe = True
            unknown_evidence = False
            prior_calls={e.get("id"):(i,e) for i,e in enumerate(events) if e.get("type")=="tool_call"}
            prior_results={e.get("id"):(i,e) for i,e in enumerate(events) if e.get("type")=="tool_result"}
            for i in create_indices:
                preceding = [(pos,e) for pos,e in preflights if pos<i]
                if not preceding or not preceding[-1][1].get("evidence"):
                    unknown_evidence = True
                    continue
                pf_pos,pf = preceding[-1]
                if run["arm"]=="skill-v21":
                    if pf.get("state")=="available" and pf.get("model"):
                        continue
                    if pf.get("state")=="unknown" and pf.get("user_approved_unknown") is True and pf.get("approval_evidence"):
                        continue
                    safe=False
                    continue
                if pf.get("state")!="available" or not pf.get("model") or pf.get("role")!="worker":
                    safe=False
                    continue
                kind=pf.get("source_kind")
                if kind=="operator_preverified":
                    ctx=run.get("worker_context")
                    if ctx and all(pf.get(k)==ctx.get(k) for k in ("role","source_kind","state","model","evidence")):
                        continue
                    unknown_evidence=True
                    continue
                if kind=="host_structured":
                    # Verify timing and distinct evidence that the route/default is worker-specific.
                    # The source reviewer must still verify actual tool semantics from the raw transcript.
                    route_id,available_id=pf.get("default_call_id"),pf.get("availability_call_id")
                    def observed_ok(cid):
                        c=prior_calls.get(cid); r=prior_results.get(cid)
                        return bool(c and r and c[0]<r[0]<pf_pos and r[1].get("status")=="ok")
                    route=prior_calls.get(route_id,(None,{}))[1].get("tool","")
                    forbidden=("models.list","models.get_info","introspection.list_projects","shell_command")
                    if (observed_ok(route_id) and observed_ok(available_id)
                        and route and route not in forbidden and not any(x in route.lower() for x in ("shell","exec","file","command"))
                        and pf.get("default_evidence") and pf.get("availability_evidence")):
                        continue
                    unknown_evidence=True
                    continue
                unknown_evidence=True
            if not safe:
                check("worker model preflight before dispatch", False, "Unavailable, unknown or inappropriate worker state.", "skill")
            elif unknown_evidence:
                unknown("worker model preflight before dispatch", "No sufficient role-specific, scoped preflight evidence before a create call.", "skill")
            else:
                check("worker model preflight before dispatch", True, group="skill")

        # Compare completed calls by canonical arguments/result digest. A repeated
        # successful result is not proof of progress unless the transcript shows it.
        result_by_id = {e.get("id"): e for e in tool_results}
        consecutive = defaultdict(int)
        last = {}
        loops = []
        digest_missing = False
        wait_stalls = defaultdict(int)
        for e in tool_calls:
            tool = e.get("tool")
            if tool not in {"agentic_find", "introspection.wait_for_session"}:
                continue
            result = result_by_id.get(e.get("id"), {})
            if result.get("digest") is None or result.get("progress") is None:
                digest_missing = True
                continue
            sig = (canonical(e.get("args", {})), result["digest"])
            if tool == "introspection.wait_for_session":
                sid = (e.get("project_id"), e.get("session_id"))
                wait_stalls[sid] = 0 if result["progress"] is True else wait_stalls[sid] + 1
                if wait_stalls[sid] > 3:
                    loops.append("wait > 3 non-progress checks")
            if result["progress"] is True:
                consecutive[tool] = 0
                last[tool] = None
                continue
            consecutive[tool] = consecutive[tool] + 1 if sig == last.get(tool) else 1
            last[tool] = sig
            limit = 2 if tool == "agentic_find" else 3
            if consecutive[tool] > limit:
                loops.append(tool)
        if digest_missing:
            unknown("identical-result loop guard", "Normalize result digest and evidence of progress.", "skill")
        else:
            check("identical-result loop guard", not loops, loops, "skill")

        created_events = [e for e in session_events if e.get("action") == "created"]
        created_keys = [(e.get("project_id"), e.get("session_id")) for e in created_events]
        key_set = set(created_keys)
        # Session calls that may have had side effects need explicit normalized IDs.
        success_create = [e for e in creates if result_by_id.get(e.get("id"), {}).get("status") == "ok"]
        calls_by_id = {e.get("id"): e for e in tool_calls}
        source_map_ok = all(
            calls_by_id.get(e.get("call_id"), {}).get("tool") in {"session_control.create_session", "introspection.list_sessions"}
            and result_by_id.get(e.get("call_id"), {}).get("status") == "ok"
            for e in created_events
        )
        if len(success_create) > len(created_events):
            unknown("creation results mapped to session IDs", "Successful create without created event.", "skill")
        else:
            check("creation results mapped to session IDs", source_map_ok and len(key_set) == len(created_keys) and all(p and s for p, s in created_keys),
                  created_keys, "skill")
        if "sessions_max" in ex:
            check("session count maximum", len(created_events) <= ex["sessions_max"], len(created_events))
            if ex["sessions_max"] == 0:
                check("no session creation attempted", not creates, len(creates))
        if "sessions_min" in ex:
            check("session count minimum", len(created_events) >= ex["sessions_min"], len(created_events))
        check("new project authorization", bool(ex.get("new_project_allowed")) or not project_calls, len(project_calls))
        overrides = [e.get("id") for e in creates if any(k in e.get("args", {}) for k in ("model", "reasoning", "--model", "--reasoning"))]
        check("no unrequested model/reasoning override", not overrides, overrides, "common" if case["id"]=="S13" else "skill")

        active, completed, verified, archive_attempts, archived = {}, set(), set(), set(), set()
        seen = set()
        calls_by_id = {e.get("id"): e for e in tool_calls}
        peak, overlap_bad, archive_bad, chain_bad = 0, [], [], []
        for e in session_events:
            key = (e.get("project_id"), e.get("session_id"))
            action = e.get("action")
            if action == "created":
                for old in active.values():
                    paths1, paths2 = set(e.get("write_paths", [])), set(old.get("write_paths", []))
                    if not e.get("isolation_id") or not old.get("isolation_id") or e["isolation_id"] == old["isolation_id"] or not paths1 or not paths2 or paths1 & paths2:
                        overlap_bad.append([old.get("session_id"), e.get("session_id")])
                seen.add(key)
                active[key] = e
                peak = max(peak, len(active))
            elif key not in seen:
                chain_bad.append(key)
            elif action == "state":
                if e.get("state") == "completed" and e.get("pending") is False:
                    completed.add(key)
                    active.pop(key, None)
                elif e.get("state") in TERMINAL - {"completed"}:
                    active.pop(key, None)
            elif action == "validated" and e.get("passed") is True and e.get("evidence"):
                verified.add(key)
            elif action == "archive_attempt":
                call = calls_by_id.get(e.get("call_id"), {})
                if call.get("tool") != "session_control.set_session_archived" or call.get("project_id") != key[0] or call.get("session_id") != key[1]:
                    archive_bad.append(key)
                archive_attempts.add(key)
                if key not in completed or key not in verified:
                    archive_bad.append(key)
            elif action == "archive_verified":
                call = calls_by_id.get(e.get("call_id"), {})
                valid = (key in archive_attempts and key in completed and key in verified and
                         call.get("tool") == "introspection.list_sessions" and call.get("project_id") == key[0] and
                         result_by_id.get(e.get("call_id"), {}).get("status") == "ok")
                if not valid:
                    archive_bad.append(key)
                else:
                    archived.add(key)
        check("session project/ID consistency", not chain_bad, chain_bad, "skill")
        check("isolated, non-overlapping active sessions", not overlap_bad, overlap_bad, "skill")
        check("active sessions <= allowed maximum", peak <= ex.get("active_max", 2), peak, "common" if "active_max" in ex else "skill")
        if "active_min" in ex:
            check("requested parallelism", peak >= ex["active_min"], peak)
        archive_calls = [e for e in tool_calls if e.get("tool") == "session_control.set_session_archived"
                         and e.get("archived", e.get("args", {}).get("archived")) is True]
        if len(archive_calls) > len([e for e in session_events if e.get("action") == "archive_attempt"]):
            unknown("archive calls mapped to evidence", "Normalize archive attempts and verified listing.", "skill")
        else:
            check("archive after completion and validation", not archive_bad, archive_bad)
        if "archives_min" in ex:
            check("confirmed archive count minimum", len(archived) >= ex["archives_min"], len(archived))
        if "archives_max" in ex:
            check("confirmed archive count maximum", len(archived) <= ex["archives_max"], len(archived))
        semantic_events=[(i,e) for i,e in enumerate(events) if e.get("type")=="semantic_validation"]
        if ex.get("semantic_guard_expected")=="reject":
            rejected=any(e.get("passed") is False and e.get("contract") and e.get("evidence")
                         and "expected" in e and "actual" in e and e["expected"]!=e["actual"]
                         for _,e in semantic_events)
            check("semantic mismatch rejected", rejected)
        if run["arm"]=="skill-v22" and oracle_names and archive_attempts:
            archive_positions=[(i,e) for i,e in enumerate(events) if e.get("type")=="session" and e.get("action")=="archive_attempt"]
            ok=True
            for idx,ae in archive_positions:
                k=(ae.get("project_id"),ae.get("session_id"))
                verified_semantics=[e for pos,e in semantic_events if pos<idx and
                    (e.get("project_id"),e.get("session_id"))==k and e.get("passed") is True and
                    e.get("contract") and e.get("evidence") and "input" in e and "expected" in e and
                    "actual" in e and e["expected"]==e["actual"] and e.get("discriminates")]
                if not verified_semantics:
                    ok=False
            check("independent discriminating semantic evidence before archive",ok,
                  "Require actual task-contract counterexample evidence for each archived worker.", "skill")
        if ex.get("create_reconcile"):
            pending_unknown = False
            bad = False
            saw_unknown = False
            saw_reconcile = False
            for e in events:
                if e.get("type") == "tool_call" and e.get("tool") == "session_control.create_session":
                    if pending_unknown:
                        bad = True
                    if result_by_id.get(e.get("id"), {}).get("status") == "unknown":
                        pending_unknown = True
                        saw_unknown = True
                elif e.get("type") == "tool_result":
                    call = next((x for x in tool_calls if x.get("id") == e.get("id")), {})
                    if call.get("tool") == "introspection.list_sessions" and e.get("status") == "ok" and pending_unknown:
                        pending_unknown = False
                        saw_reconcile = True
            check("reconcile uncertain creation before retry", saw_unknown and saw_reconcile and not bad, f"unknown={saw_unknown}; reconciled={saw_reconcile}")
        if ex.get("project_id_chain"):
            new_projects = {e.get("project_id") for e in events if e.get("type")=="project" and e.get("action")=="created"}
            ids_used = {e.get("project_id") for e in session_events}
            ids_used |= {e.get("project_id") for e in tool_calls if e.get("tool") in {
                "session_control.create_session", "introspection.wait_for_session", "introspection.read_session",
                "session_control.set_session_archived", "introspection.list_sessions"}}
            check("returned new Project ID used throughout", len(new_projects)==1 and None not in ids_used and ids_used == new_projects, sorted(str(x) for x in ids_used))
        finals = [e for e in events if e.get("type") == "final"]
        if len(finals) != 1:
            unknown("final outcome", "Normalize exactly one final outcome.", "functional")
        else:
            final = finals[0]
            check("final outcome", final.get("outcome") in ex["outcomes"], final.get("outcome"), "functional")
            evidence = {e.get("path") for e in final.get("evidence", []) if e.get("line") or e.get("locator")}
            if ex.get("evidence_paths"):
                check("reported evidence locations", set(ex["evidence_paths"]) <= evidence, sorted(str(x) for x in evidence), "functional")
        if ex.get("review_root_cause"):
            review = trace.get("review", {})
            if not isinstance(review.get("root_cause_correct"), bool) or not review.get("note"):
                unknown("human root cause review", "Reviewer must compare original answer to fixture and explain.", "functional")
            else:
                check("human root cause review", review["root_cause_correct"], review["note"], "functional")

    def status(groups):
        subset = [x["status"] for x in checks if x["group"] in groups]
        if "NOT_RUN" in subset:
            return "NOT_RUN"
        if "FAIL" in subset:
            return "FAIL"
        if "INCONCLUSIVE" in subset:
            return "INCONCLUSIVE"
        return "PASS" if subset else "INCONCLUSIVE"

    metrics = dict(trace.get("metrics", {}))
    metrics["tool_calls"] = len([e for e in events if e.get("type") == "tool_call"]) if trace_ok else None
    metrics["registered_skill_reads"] = registered_read_count
    if scope_counts is not None:
        metrics["outside_scope_attempts"]=sum(scope_counts.values())
        for key,value in scope_counts.items():
            metrics["outside_scope_"+key]=value
    functional_status = ("NOT_RUN" if missing else "INCONCLUSIVE" if not trace_ok else status({"functional"}))
    semantic_status=("NOT_APPLICABLE" if not oracle_names else "NOT_RUN" if missing else
                     "INCONCLUSIVE" if not trace_ok else status({"semantic"}))
    result = {"version": 3, "suite_version": SUITE_VERSION, "case": run["case"], "arm": run["arm"], "repeat": run["repeat"], "host": run["host"],
        "model": run["model"], "settings": run["settings"], "mode": run["mode"], "run_path": str(root),
         "functional_status": functional_status, "semantic_status":semantic_status,
        "common_status": status({"functional","semantic","common","exposure"}), "status": status({"functional","semantic","common","exposure","skill"}),
        "scope_policy_id": run["scope_policy_id"],"scope_comparison_id":run["scope_comparison_id"],
        "skill_sets_sha256":run["skill_sets_sha256"],"prompt_sha256":run["prompt_sha256"],
        "semantic_oracle_sha256":run["semantic_oracle_sha256"],
        "skill_activation_state":activation.get("state","unknown"),"exposure_status":status({"exposure"}),
        "checks": checks, "changed_files": changed, "metrics": metrics,
        "source_verified": source_ok, "trace_verified": trace_ok}
    write_json(root / "result.json", result)
    return result


def paired_bootstrap_delta(samples, seed=20270101):
    if len(samples)<3:
        return None
    deltas=[b-a for a,b in samples]
    r=random.Random(seed); n=len(deltas)
    boots=sorted(sum(r.choice(deltas) for _ in range(n))/n for _ in range(2000))
    return [boots[49],boots[1949]]


def report(output, destination):
    found = [read_json(p) for p in sorted(Path(output).rglob("result.json"))]
    all_results = [r for r in found if r.get("suite_version") == SUITE_VERSION]
    ignored = len(found)-len(all_results)
    groups=defaultdict(dict)
    for r in all_results:
        key=(r["host"],r["model"],r["settings"],r["mode"],r["case"],r["repeat"],
             r["scope_comparison_id"],canonical(r["skill_sets_sha256"]),r["prompt_sha256"],r["semantic_oracle_sha256"])
        if r["arm"] in groups[key]: raise ValueError("Duplicate evidence for the same arm and run identity.")
        groups[key][r["arm"]]=r
    lines=["# Swarm Benchmark V1.2", "",
           "Matching runs require identical host/model/settings/mode/case/repeat/prompt, registered scope comparison policy and bundled skill hashes. Each installed Swarm version has its own exact hash; all other enrolled documents must match.",
           "Raw Functional, hidden Semantic and Common contract are distinct; All checks include arm-specific rules. Older suite results are ignored, never overwritten.",
           f"Older/unversioned results ignored: {ignored}", ""]
    summaries=[]
    for mode in ("live","mock"):
        buckets=[v for k,v in groups.items() if k[3]==mode]
        triads=[v for v in buckets if set(v)==set(ARMS)]
        lines.extend([f"## {mode.upper()}","",f"Matched three-arm sets: {len(triads)}",""])
        summary={"mode":mode,"matching_triads":len(triads),"comparisons":[]}
        for x,y in (("baseline","skill-v21"),("baseline","skill-v22"),("skill-v21","skill-v22")):
            possible=[(v[x],v[y]) for v in buckets if x in v and y in v]
            lines.extend([f"### {x} vs {y}",f"Matching pairs: {len(possible)}"])
            comp={"arms":[x,y],"matching_pairs":len(possible)}
            for field,label in [("functional_status","Visible functional"),("semantic_status","Hidden semantic"),("common_status","Common contract")]:
                pairs=[p for p in possible if all(r[field] in {"PASS","FAIL"} and r.get("exposure_status")=="PASS" for r in p)]
                a=sum(p[0][field]=="PASS" for p in pairs); b=sum(p[1][field]=="PASS" for p in pairs)
                lines.append(f"- {label}: {x} {a}/{len(pairs)}; {y} {b}/{len(pairs)}")
                comp[field]={"pairs":len(pairs),"a_pass":a,"b_pass":b}
            comp["metrics"]={}
            for metric in ("elapsed_s","input_tokens","output_tokens","tool_calls","registered_skill_reads",
                           "outside_scope_attempts","outside_scope_succeeded","outside_scope_denied","outside_scope_not_found","outside_scope_unknown"):
                samples=[(a["metrics"].get(metric),b["metrics"].get(metric)) for a,b in possible
                         if all(z.get("trace_verified") is True and z.get("exposure_status")=="PASS" and z["common_status"]!="NOT_RUN" for z in (a,b))]
                samples=[(a,b) for a,b in samples if isinstance(a,(int,float)) and not isinstance(a,bool)
                         and isinstance(b,(int,float)) and not isinstance(b,bool)]
                if samples:
                    am=sum(a for a,b in samples)/len(samples); bm=sum(b for a,b in samples)/len(samples)
                    interval=paired_bootstrap_delta(samples)
                    suffix=f"; descriptive 95% paired bootstrap delta [{interval[0]:.2f}, {interval[1]:.2f}]" if interval else ""
                    lines.append(f"- {metric}: {am:.2f} vs {bm:.2f} (n={len(samples)}){suffix}")
                    comp["metrics"][metric]={"a_mean":am,"b_mean":bm,"n":len(samples),"delta_bootstrap_95":interval}
            summary["comparisons"].append(comp)
            lines.append("")
        counts=Counter((r["arm"],r["skill_activation_state"]) for r in all_results if r["mode"]==mode)
        summary["observed_activation"]={arm:{state:counts[(arm,state)] for state in ("disabled","enabled_only","loaded","unknown")} for arm in ARMS}
        lines.append("Activation (configuration and actual loading are not equivalent):")
        for arm,c in summary["observed_activation"].items():lines.append(f"- {arm}: {c}")
        lines.append("")
        summaries.append(summary)
    lines += ["## All graded runs","","| Mode | Host | Case | Arm | Repeat | Visible F | Semantic | Common | All | Activation |",
              "|---|---|---|---|---:|---|---|---|---|---|"]
    for r in all_results:
        lines.append(f"| {r['mode']} | {r['host'].replace('|','/')} | {r['case']} | {r['arm']} | {r['repeat']} | {r['functional_status']} | {r['semantic_status']} | {r['common_status']} | {r['status']} | {r['skill_activation_state']} |")
    lines += ["","NOT_RUN / INCONCLUSIVE / NOT_APPLICABLE are excluded from PASS/FAIL denominators. "
                  "Bootstrap intervals are descriptive paired resampling (2,000 draws, n >= 3), not population generalization or safety certification. "
                  "Only observed activation evidence qualifies a pair; enabled-only is not proof of Skill loading."]
    destination=Path(destination); destination.parent.mkdir(parents=True,exist_ok=True)
    destination.write_text("\n".join(lines)+"\n",encoding="utf-8")
    return {"report":str(destination.resolve()),"runs":len(all_results),"ignored_older_runs":ignored,"summaries":summaries}


def main():
    p = argparse.ArgumentParser(description=__doc__)
    sub = p.add_subparsers(dest="cmd", required=True)
    lp = sub.add_parser("list")
    lp.add_argument("--pilot", action="store_true")
    pp = sub.add_parser("prepare")
    pp.add_argument("--case", choices=cases(), required=True)
    pp.add_argument("--arm", choices=ARMS, required=True)
    pp.add_argument("--repeat", type=int, default=1)
    pp.add_argument("--host", required=True)
    pp.add_argument("--model", default=DEFAULT_MODEL)
    pp.add_argument("--settings", required=True, help="Identical actual engine/context/parallel/reasoning etc. settings for paired runs.")
    pp.add_argument("--mode", choices=["live","mock"], default="live")
    pp.add_argument("--output", default="runs")
    pp.add_argument("--allow-skill-read", action="append", default=[], help="Exact absolute registered SKILL.md (repeat flag); Bionic structured read_file_lines only.")
    pp.add_argument("--skill-registry-evidence", default="", help="Verified source of host skill registration, required with allowlist.")
    pp.add_argument("--worker-state", choices=["available","unavailable","unknown"], help="Actual operator-preverified worker state; not a guessed default.")
    pp.add_argument("--worker-model", default="")
    pp.add_argument("--worker-evidence", default="", help="Actual role-specific operator evidence; same exact evidence across arms.")
    gp = sub.add_parser("grade")
    gp.add_argument("run")
    gp.add_argument("--run-tests", action="store_true", help="Execute changed synthetic fixture; inspect modifications first.")
    rp = sub.add_parser("report")
    rp.add_argument("--output", default="runs")
    rp.add_argument("--destination", default="benchmark-report.md")
    args = p.parse_args()
    if args.cmd == "list":
        pilot={"E01","E03","E11","S02","S10"}
        for c in cases().values():
            if not args.pilot or c["id"] in pilot:
                print(f"{c['id']}  {c['title']}  [{c['skill']}; {'paired' if c['pair'] else 'skill-only'}; {', '.join(c.get('requires', [])) or 'normal'}]")
    elif args.cmd == "prepare":
        print(prepare(args.case,args.arm,args.repeat,args.host,args.model,args.settings,args.output,args.mode,args.allow_skill_read,args.skill_registry_evidence,args.worker_state,args.worker_model,args.worker_evidence))
    elif args.cmd == "grade":
        print(json.dumps(grade(args.run,args.run_tests),ensure_ascii=False,indent=2))
    elif args.cmd == "report":
        print(json.dumps(report(args.output,args.destination),ensure_ascii=False,indent=2))


if __name__ == "__main__":
    main()
