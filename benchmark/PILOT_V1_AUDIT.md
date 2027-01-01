# Read-only V1.0 pilot scope audit

Observation: 18 existing V1.0 result.json + normalized trace.json pairs on the user's local Mac (nine paired trials, eight distinct scenarios). Original files were read only; original grader and scores were retained.

- Original nonempty source transcript files present: 18/18. This check does not prove transcript correctness or rerun the Agent.
- Raw scope-check FAILs: 10.
- All 23 recorded outside-fixture file accesses were structured read_file_lines calls with exact matching args.path and filename SKILL.md.

| Skill document category | Recorded reads |
|---|---:|
| tdd | 10 |
| introspection | 5 |
| session-control | 5 |
| swarm-explore | 2 |
| swarm-it | 1 |

| Original raw grades | Baseline | Skill |
|---|---:|---:|
| Common PASS | 5/9 | 3/9 |
| All checks PASS | 4/9 | 3/9 |

Scope for V1.1 must be registered before trials, exact-path, hash-checked and read-only. This audit does not retroactively declare V1.0 passes, authenticate registry entries, or run V2.1. No private paths, raw content or IDs are disclosed.
