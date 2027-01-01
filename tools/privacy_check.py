#!/usr/bin/env python3
"""Local, conservative public-package hygiene check, not comprehensive secret scanning."""
import csv
import ipaddress
import json
import os
import re
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
# Never print matched values; only relative file/line and pattern type.
PATTERNS={
    "private-home-path": r"(?:/(?:Users|home|Volumes|private/var|root)/[\w.\-]+(?:/|\b)|[A-Za-z]:[\\/](?:Users|Documents and Settings)[\\/][\w.\-]+)",
    "native-uuid-like": r"\b[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}\b",
    "private-file-identifier": r"\b(?:libfile|file|sess|session|project|chat|conv)_[0-9a-f]{24,}\b",
    "private-key-block": r"-----BEGIN (?:[A-Z]+ )?PRIVATE KEY-----",
    "known-secret-prefix": r"\b(?:sk-(?:proj-)?[\w-]{16,}|gh[pousr]_[\w]{20,}|github_pat_[\w_]{20,}|AKIA[A-Z0-9]{16}|ASIA[A-Z0-9]{16}|xox[baprs]-[\w-]{12,}|AIza[\w-]{30,})\b",
    "bearer-like": r"\bBearer\s+[\w.\-+/=]{20,}\b",
    "jwt-like": r"\beyJ[\w-]{10,}\.eyJ[\w-]{10,}\.[\w-]{12,}\b",
    "credential-assignment": r"""(?i)\b(?:api[_-]?key|access[_-]?token|secret[_-]?key|password|client[_-]?secret)\b\s*[:=]\s*["'][^"'\s]{10,}["']""",
    "phone-like": r"(?<![\w])09\d{8}(?![\w])",
}
EMAIL=re.compile(r"(?i)\b[\w.+%-]+@[\w.-]+\.[a-z]{2,}\b")
IP=re.compile(r"(?<![\w.])(?:\d{1,3}\.){3}\d{1,3}(?![\w.])")
BAD_PARTS={".git",".ssh","private","runs","worktrees","__pycache__",".pytest_cache",".venv"}
BAD_SUFFIXES={".sqlite",".sqlite3",".db",".log",".key",".pem",".p12",".pfx",".gguf",".safetensors",".bin",".zip",".tar",".gz",".pyc"}
ALLOWED_SYNTHETIC_EMAILS={"fixture@example.invalid"}
EXPECTED_RESULTS={"REPORT.md","results.csv","checks.json","semantic-summary.json","benchmark-report-v1.2-raw.md"}

def candidates(root):
    # Exclude the repository's own Git metadata in a checkout; it is not
    # distributed by this package and past Git history needs separate review.
    for parent, dirs, files in os.walk(root, followlinks=False):
        parent=Path(parent)
        if parent==root and ".git" in dirs:
            dirs.remove(".git")
        if parent==root and ".git" in files:
            files.remove(".git")  # linked worktree metadata
        for name in sorted(dirs+files):
            yield parent/name

def scan(root=ROOT):
    findings=[]
    total=0
    for p in candidates(root):
        rel=p.relative_to(root)
        if p.is_symlink():
            findings.append((str(rel),0,"symlink"));continue
        if any(part in BAD_PARTS for part in rel.parts):
            findings.append((str(rel),0,"private/cache directory"));continue
        if not p.is_file():continue
        total+=1
        if p.name.startswith((".env","transcript")) or p.suffix.lower() in BAD_SUFFIXES or p.name==".DS_Store":
            findings.append((str(rel),0,"private/binary filename"));continue
        try:
            s=p.read_text(encoding="utf-8")
        except (OSError,UnicodeError):
            findings.append((str(rel),0,"unreadable/non-UTF8 file"));continue
        for lineno,line in enumerate(s.splitlines(),1):
            for label,pattern in PATTERNS.items():
                if re.search(pattern,line):
                    findings.append((str(rel),lineno,label))
            for email in EMAIL.findall(line):
                if email.lower() not in ALLOWED_SYNTHETIC_EMAILS:
                    findings.append((str(rel),lineno,"email-like"))
            for address in IP.findall(line):
                try: ipaddress.ip_address(address)
                except ValueError: continue
                findings.append((str(rel),lineno,"IP-like"))
    folder=root/"results/v1.2-bionic-12runs"
    if set(p.name for p in folder.iterdir())!=EXPECTED_RESULTS:
        findings.append((str(folder.relative_to(root)),0,"unexpected public result entries"))
    checks=json.loads((folder/"checks.json").read_text())
    expected_check_keys={"case","repeat","arm","functional_status","semantic_status","common_status","status","skill_activation_state","checks"}
    if any(set(r)!=expected_check_keys or any(set(c)!={"check","status","group"} for c in r["checks"]) for r in checks):
        findings.append(("results/v1.2-bionic-12runs/checks.json",0,"unexpected trace/detail fields"))
    with (folder/"results.csv").open(newline="",encoding="utf-8") as f:
        cols=csv.DictReader(f).fieldnames
    if set(cols or ())!={"case","repeat","arm","functional_status","semantic_status","common_status","status","skill_activation_state","elapsed_s","tool_calls","input_tokens","output_tokens","registered_skill_reads","outside_scope_attempts","outside_scope_succeeded","outside_scope_denied","outside_scope_not_found","outside_scope_unknown"}:
        findings.append(("results/v1.2-bionic-12runs/results.csv",0,"unexpected data fields"))
    semantic=json.loads((folder/"semantic-summary.json").read_text())
    if any(set(r)!={"case","arm","inputs","mismatches","oracle","source"} for r in semantic):
        findings.append(("results/v1.2-bionic-12runs/semantic-summary.json",0,"unexpected data fields"))
    return total,findings

if __name__=="__main__":
    count,findings=scan()
    for file,line,label in findings:
        print(f"REVIEW: {file}:{line}: {label}")
    print(f"Checked {count} files; {len(findings)} flagged items; working tree only (excludes Git metadata); manual review still required.")
    raise SystemExit(bool(findings))
