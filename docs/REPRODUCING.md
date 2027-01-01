# Benchmark reproduction

The benchmark/ directory contains the unmodified V1.2 archive contents, including its bundled V2.1/V2.2 comparator Skills, fixtures, oracle, tests and protocol. The root swarm-explore differs from benchmark/skills/swarm-explore only by a version marker; root swarm-it v0.2.0 differs intentionally. The benchmark/skills and benchmark/skills-v2.1 copies are frozen historical comparators, not the current runtime skill. See release-manifest.json for bytes. The new behavior needs independent native validation via WORKER_PERMISSIONS.md; do not re-score the historical pilot.

Historical native public data are under results/v1.2-bionic-12runs/. The narrative REPORT.md is a privacy-reviewed derivative (one unrelated post-test setting omitted); structured results, checks and oracle summary are unchanged. The original pilot was reduced to 12 runs at the user's request (3 E01 triads + 1 S02 triad). Do not claim the 45-run plan completed. Do not run all 45 automatically; the selected pilot can be limited by the operator. The report explicitly preserves FAIL and untested cases.

First verify the release; then from benchmark/:

```sh
python3 -B -m unittest discover -s tests -v
python3 -B bench.py list --pilot
```

See the original benchmark/README.md, TRACE_FORMAT.md and PILOT_PROTOCOL.md. For a new native Bionic run, record exact settings, verified role-specific worker route, skill file registration and actual content exposure before submission. Prepare distinct fixture/project and a new dialogue per arm; send the original PROMPT.txt, collect native tool calls and results and normalize the trace without inventing evidence. Grade before swapping the registered bytes. Use --run-tests only after reviewing candidate code, in an isolated environment; execution is not sandboxed by the benchmark.

Original grade summaries are preserved. Read PRIVACY_REVIEW.md for the public narrative redaction. Raw transcripts are not in this repository. Others can reproduce the procedure and compare against anonymized data, but cannot independently reconstruct every historical native event from these summaries alone.

For community submissions: report environment, model and exact engine build if actually known, case/repeat/order, active Skill hash, functional/semantic/common/All status, observed scope attempts, workflow elapsed/tool counts (not decode throughput), changes and limitations. Do not publish raw user conversations, real project paths, native identifiers, keys, model reasoning or personal configuration.
