# Public release privacy review / 公開資料隱私檢查

Scope: this V0.3.1 experimental release only. No scanning of private host settings, real projects, accounts, model caches or raw transcripts. This review does not establish that any external host or future user runs are private.

## Review and redaction

- Checked all included text, filenames, directory structure, public CSV/JSON data schemas and obvious credential/identifier patterns using local review and the offline privacy checker; no actual secrets, real filesystem user paths, native session/project IDs, raw conversation transcripts, private host settings files, machine identifiers or model weights were identified in the final inspected package.
- The only intended personal attribution is the user-confirmed public copyright handle `owo0324-owo`. The Git fixture uses a synthetic reserved-domain email address; example paths and IDs are artificial.
- Historical test report: one unrelated post-test restored model identifier has been omitted, accompanied by a public privacy notice. The original report is retained separately; its source digest is recorded in release-manifest.json. All structured scores, grader summaries, test environment (hardware, tested model, engine and relevant configuration), historical benchmark and frozen comparator Skill bytes remain unchanged. Those environment details are intentionally retained in the report for reproducibility, not claimed to be anonymous against all possible linkage.
- Public `checks.json` contains check labels/status/group only and no detailed trace content; results CSV and semantic summary are aggregate/run-level synthetic evidence. Neither includes native conversation IDs. Source archive hashes identify package content, not secret tokens.
- No actual raw host logs, transcripts, settings, .env files, database, repositories' Git histories, credentials, or model assets are bundled. Runtime state files contain only task/session/worker/workspace identifiers and lifecycle metadata, and are excluded by .gitignore. Archive timestamps are normalized and no extended attributes are included in the ZIP.

## Limits and before posting

Run `python3 -B tools/privacy_check.py` and manually review the final staged files before a public GitHub push. The checker covers the working tree, not repository history; review any existing Git history separately. Pattern checks can miss unusual secrets, encodings, context-dependent identifiers or sensitive combinations, and are not a formal privacy audit or guarantee. The package's .gitignore is preventative guidance, not a security boundary; never copy an entire runtime or Downloads folder to GitHub.

公開前再次檢查即將上傳的檔案與提交記錄。保留的模型、硬體及測試配置是重現所需，而非絕對匿名資料；如不希望公開這些資訊，應另外刪減。工具僅做本機檔案與常見模式檢查，不會掃描你的真實資料，也不能保證完全排除敏感資訊。
