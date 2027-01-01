# Install and use / 安裝及使用

## Bionic only for v0.2.0

Read [the safety warnings](../SAFETY.md) first. Do not authorize changes to production or private data merely by selecting a Skill; use a disposable project and independently review the actual native behavior.

The two folders in root skills/ are the release deliverables. The root swarm-explore remains byte-identical to V2.2; swarm-it is updated and not yet validated in a native run. The benchmark copies remain historical. Install via the actual Bionic instance's existing skill registration/import UI or already-confirmed registered folder. No fixed OS application-data path is assumed; do not search an entire host folder or overwrite settings to install them.

1. Back up any existing swarm-explore and swarm-it files and their activation settings.
2. Import the two complete named folders individually, or place them in their exact confirmed registered locations only after authorizing replacement. Do not import benchmark/skills-v2.1 or the entire repository as a runtime skill directory.
3. Confirm that Bionic registers the expected names, actual file hashes and activation policy (see release-manifest.json). Start a fresh conversation.
4. The Skills are instructions; actual effects depend on native tools and the host's permissions. Use an isolated test project before using code that matters.

## Examples (adapt scope to a real test project)

- Read-only: "請唯讀定位這個專案裡重複工具呼叫的根因；先直接查看已知檔案，不要修改。"
- Parallel read-only (when genuinely required): "請在這個專案內使用探索子代理檢查以下互相獨立的模組；只讀、不要寫入。"
- Worker: explicitly select `@swarm-it` in Bionic and request "我授權工作子代理修復指定問題，只能修改指定檔案；先確認實際 worker model 可用，主模型親自核對 diff、反例及回歸；通過才封存。"

Manual skill selection is not itself authorization to modify. If the real worker model route is unavailable/unknown, supply trusted task-specific evidence or stop; do not scan host configuration or change model settings. Missing exploration delegation can fall back to a direct read-only investigation, with that limitation disclosed. Bionic host permission checks still apply. Before the first actual work dispatch, choose the worker Session command approval mode from the real Host-supported options. Choose once for this task or explicitly allow reuse in the same parent conversation/project; a new context without trusted saved authorization asks again. See [worker permission selection](WORKER_PERMISSIONS.md).

## Remove/rollback

Use the original Bionic skill registration controls to disable/remove only these two Skill entries, or restore the two files from your own backup. Do not delete model weights, project databases or unrelated settings.
