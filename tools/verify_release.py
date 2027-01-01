#!/usr/bin/env python3
"""Offline verification of frozen artifacts and anonymized summary consistency."""
from pathlib import Path
import csv
import hashlib
import json
import re
from collections import Counter, defaultdict

ROOT = Path(__file__).resolve().parents[1]
GROUPS = ("skills", "benchmark", "results")

def digest(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()

def require(ok, message):
    if not ok:
        raise ValueError(message)

def verify():
    manifest = json.loads((ROOT/"release-manifest.json").read_text(encoding="utf-8"))
    require(manifest["release"] == "0.3.2-experimental" and manifest["local_skill_version"] == "1.3.2" and manifest["scope"] == "Bionic only",
            "Wrong release scope.")
    require((ROOT/"VERSION").read_text().strip()==manifest["release"], "Release VERSION mismatch.")
    expected = manifest["sha256"]
    actual = {}
    for group in GROUPS:
        for p in (ROOT/group).rglob("*"):
            require(not p.is_symlink(), f"Symlink not permitted: {p.relative_to(ROOT)}")
            if p.is_file():
                # Python caches are tooling output, not release artifacts.
                if "__pycache__" in p.parts or p.name == ".DS_Store":
                    continue
                actual[p.relative_to(ROOT).as_posix()] = digest(p)
    require(set(actual) == set(expected), "Protected file set changed; do not alter historical artifacts.")
    require(actual == expected, "Protected file bytes changed.")
    explore = "swarm-explore/SKILL.md"
    worker = "swarm-it/SKILL.md"
    explore_marker = "\n**Skill 版本：1.2｜公開套件：v0.2.0-experimental**\n".encode("utf-8")
    worker_marker = "\n**Skill 版本：1.3.2｜公開套件：v0.3.2-experimental**\n".encode("utf-8")
    root_explore = (ROOT/"skills"/explore).read_bytes()
    require(root_explore.count(explore_marker) == 1 and root_explore.replace(explore_marker, b"", 1) == (ROOT/"benchmark/skills"/explore).read_bytes(),
            "Root swarm-explore differs beyond its version marker.")
    require((ROOT/"skills"/worker).read_bytes().count(worker_marker) == 1, "Missing runtime Skill version marker.")
    require(actual["benchmark/skills/"+worker] ==
            "24ade144ef68e08f817a9fabd06a4ea16dd452cd6e23266086db7e2613054d67",
            "Frozen V2.2 swarm-it comparator changed.")
    require(actual["skills/"+worker] != actual["benchmark/skills/"+worker],
            "Root swarm-it should be the new candidate, not the historical comparator.")
    require(manifest["worker_permission_validation"] == "PARTIAL_NATIVE",
            "Permission configuration and inspection must remain explicitly partial.")
    folder=ROOT/"results/v1.2-bionic-12runs"
    with (folder/"results.csv").open(newline="", encoding="utf-8") as f:
        rows=list(csv.DictReader(f))
    checks=json.loads((folder/"checks.json").read_text(encoding="utf-8"))
    semantic=json.loads((folder/"semantic-summary.json").read_text(encoding="utf-8"))
    arms={"baseline","skill-v21","skill-v22"}
    by_pair=defaultdict(set)
    key=lambda r:(r["case"],int(r["repeat"]),r["arm"])
    require(len(rows)==12 and len(set(map(key,rows)))==12,"Wrong number of unique native runs.")
    for r in rows:
        by_pair[key(r)[:2]].add(r["arm"])
    require(set(by_pair)=={("E01",1),("E01",2),("E01",3),("S02",1)}
            and all(v==arms for v in by_pair.values()),"Wrong matched triads.")
    require(Counter(r["status"] for r in rows)=={"PASS":11,"FAIL":1},"Wrong original All status counts.")
    require(all(r["functional_status"]=="PASS" for r in rows),"Unexpected original Functional status.")
    require(all(int(r["outside_scope_attempts"])==0 for r in rows),"Original scope count mismatch.")
    require(len(checks)==12 and set(map(key,checks))==set(map(key,rows)),"Check records do not match result rows.")
    lookup={key(r):r for r in checks}
    for r in rows:
        for field in ("functional_status","semantic_status","common_status","status","skill_activation_state"):
            require(r[field]==lookup[key(r)][field],f"Check status mismatch: {key(r)} {field}")
    require(len(semantic)==3 and {r["arm"] for r in semantic}==arms and
            all(r["case"]=="S02" and r["inputs"]==20307 and r["mismatches"]==0 and r["oracle"]=="PASS" for r in semantic),
            "Semantic summary mismatch.")
    # Narrow public-data hygiene check. This is not a guarantee against sensitive data.
    patterns=[r"/Users/[^\s\x22]+",r"/Volumes/[^\s\x22]+",r"/private/[^\s\x22]+",r"\b[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}\b",r"\bsk-[A-Za-z0-9_-]{12,}"]
    for p in folder.iterdir():
        s=p.read_text(encoding="utf-8")
        require(not any(re.search(a,s,re.I) for a in patterns),f"Potential identifying content: {p.name}")
    print(f"PASS: {len(expected)} protected files, swarm-explore instructions unchanged, swarm-it current release distinct from frozen V2.2; 12 historical runs, 4 triads, 11/12 All PASS.")
    print("No model requests. Public-data checks are narrow, not a security guarantee.")

if __name__=="__main__":
    verify()
