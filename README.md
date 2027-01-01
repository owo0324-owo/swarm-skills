# Swarm Skills

Bionic-native agent workflows for read-only code exploration and bounded delegated software changes.

**Experimental release: v0.2.0-experimental (local Skills 1.2)** · [繁體中文](README.zh-TW.md) · [Installation](docs/INSTALL.md) · [Benchmark](benchmark/README.md)

> **Warning — experimental AI-agent instructions.** Not a sandbox or security mechanism. A delegated agent can make mistakes, modify files, run commands or expose data through enabled tools. Back up your project, use a disposable or appropriately sandboxed workspace, grant minimal permissions, and independently review changes. Do not run unreviewed candidate code using benchmark `--run-tests`. Read [SAFETY.md](SAFETY.md) before use.

This release packages the RC2 instructions and changes `swarm-it` to require an explicit worker-session command approval mode before first dispatch, describes the four verified Bionic UI choices, and offers a manual draft fallback when automatic configuration is unverified; it no longer silently assumes Auto Review, the host default, or the parent mode. The root `swarm-explore` only receives a version marker; its instructions are unchanged. The frozen V2.2 comparator skills, V1.2 benchmark and all historical numerical results are unchanged; the public report omits an unrelated operational setting. **RC1 had a limited real-host prompt-level pilot. RC2/current instructions are not native-validated end to end; automatic worker mode application remains unverified.** Multi-framework support is reserved for a future release. See [worker permission selection](docs/WORKER_PERMISSIONS.md).

## What it does

| Skill | Purpose |
|---|---|
| [swarm-explore](skills/swarm-explore/SKILL.md) | Read-only investigation: use direct file evidence for small tasks; delegate independent exploration only when useful, and verify findings directly. |
| [swarm-it](skills/swarm-it/SKILL.md) | Explicitly authorized worker sessions: confirm the user-selected worker command approval mode, verify the actual model route, isolate the permitted work, delegate, independently validate semantics/tests, and confirm archival when finished. |

Swarm is an instruction-based workflow, not a model, an inference engine, a sandbox or a security product. The Skills require the Bionic host's native tools (including agentic_find or session_control/introspection as applicable). Standard LM Studio chat/API access alone is not sufficient. The only tested model to date is NemoChonk-Nano-95B-A7B IQ3_XXS in Bionic on a Mac Studio M5 Max 64 GB. No other model, framework, parallel throughput or long-context behavior has been validated.

## Install

Read [docs/INSTALL.md](docs/INSTALL.md). Import the two folders in `skills/` using the Bionic instance's existing skill import/registration workflow. Back up existing skills before replacement. Read-only exploration may be selected automatically; work delegation needs explicit authorization. No server, API key, Python dependency or configuration patch is needed to import the Skills themselves.

## Native pilot results — V2.2 + benchmark V1.2

12 native executions: 4 matched three-arm sets (three E01 sets, one S02 set). Historical V2.2 results, not evidence for the new V0.2 permission-selection behavior. Exact source, public data and limitations are included.

| Case/metric | Baseline | V2.1 | V2.2 |
|---|---:|---:|---:|
| E01 all checks (n=3) | 3/3 | 3/3 | 3/3 |
| E01 mean elapsed (s) | 43.431 | 50.322 | 52.216 |
| E01 mean tool calls | 23.67 | 20.33 | 19.00 |
| S02 functional + semantic (n=1) | 1/1 | 1/1 | 1/1 |
| S02 all checks (n=1) | 0/1 | 1/1 | 1/1 |
| S02 elapsed (s) | 58.785 | 83.043 | 137.026 |
| All checks (12 executions total) | 3/4 | 4/4 | 4/4 |

The baseline repaired S02 correctly but did not follow the required worker/archival contract. All S02 arms passed the 20,307-input independent oracle. V2.2 left stronger observed pre-archive semantic verification evidence, not proof of improved repair accuracy. E01 tool-call mean was lower but elapsed was higher; one V2.2 run used static evidence only, unlike the other eight runs. Costs include actual native workflow and reviews, not decode speed. Zero observed outside-scope attempts is not proof of security. E03/E11/S10/S17/S18 and the remaining planned repeats were not tested in this pilot. No broad speed, reliability, or multi-agent performance claim.

- [Historical public report (privacy-reviewed)](results/v1.2-bionic-12runs/REPORT.md)
- [Anonymized results](results/v1.2-bionic-12runs/results.csv)
- [Reproduction and limitations](docs/REPRODUCING.md)

## Local checks, no LLM requests

Python 3.10+ and Git for optional benchmark tooling (no third-party Python dependencies).

```sh
python3 -B tools/verify_release.py
python3 -B tools/privacy_check.py
cd benchmark
python3 -B -m unittest discover -s tests -v
python3 -B bench.py list --pilot
```

The original benchmark includes 29 scenarios and 52 evaluator self-tests. Passing these tests is not evidence of LLM behavior. Review candidate code and execute tests in a disposable environment; the evaluator is not an OS sandbox.

## Roadmap

- V0.1.0: Bionic-only source distribution and public documentation.
- V0.2 (local Skills 1.2): explicit worker command approval selection before dispatch; automatic mode application remains unverified.
- Future: independent variants for other agent frameworks, **no cross-framework interoperation**. Not part of this release.

## License and publication status

Licensed under the [MIT License](LICENSE). Copyright (c) 2027 owo0324-owo. This is an experimental release candidate, not a stable or security-certified release. See [publication checklist](docs/PUBLISH.md), [safety and disclaimer](SAFETY.md), and [security reporting](SECURITY.md). Independent community project; not affiliated with or endorsed by Bionic, LM Studio, or model/engine providers.

[RC1 pilot / RC2 limitations](docs/WORKER_PERMISSION_PILOT_2027-01-02.md)
