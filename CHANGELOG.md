# Changelog

## v0.3.4-experimental / swarm-it Skill 1.3.4 — 2027-01-02

- 每個 Session／operation 新增 permission generation（權限版本序號），並將 generation 綁定至權限授予。
- Host 查詢結果回傳時以原子交易檢查 generation；過期結果不得覆寫較新的拒絕或允許，受限操作保持 fail-closed。
- 新增延遲回傳舊允許與較新拒絕的雙線程 regression test；修正前重現 `permission_verified` 覆寫 `permission_denied`，修正後 55 項 Runtime 測試全部通過。
- 實機權限設定／查詢 API 仍未提供可稽核證據，不將離線競態測試視為實機權限驗證。
- 已透過官方 skill.install 安裝 v0.3.4-experimental，並從安裝路徑執行 allocate、權限查詢與派遣 Smoke Test；安裝後檔案 hash 與候選版一致。

## v0.3.3-experimental / swarm-it Skill 1.3.3 — 2027-01-02

- 修正 Session Creation 實際附帶 prompt 的問題：分配階段現在不送出 prompt，權限查證前不執行初始化任務。
- 派遣回應必須確認 Session 身分與可辨識狀態；unknown 或身分不符進入 `dispatch_unknown`，不再誤標為 `running`。
- 重用與派遣前驗證 Task、Session、Worker、Workspace 身分；權限狀態同步更新 Task 與 Session。
- 新增 `verifying`、`archiving`、`cancelling` 中間狀態，防止驗收、封存、取消與派遣競態覆寫結果。
- Host 能力預設為 `unknown`，僅以唯讀探測與實際回應升級；模型可用性改由 `models.get_info` 查證。
- CLI 新增 `allocate --repository ... --write-scope`、`allocate-queued`、`cancel`，並在寫入操作缺少 Worktree 時 fail-closed。
- 使用者可明確授權其他模型；預設仍不得自動切換付費雲端模型。
- Runtime 回歸測試總數為 54 項；實機無 prompt Session 建立與封存回讀已驗證，權限設定／查詢仍為 `PARTIAL_NATIVE`。

## v0.3.2-experimental / swarm-it Skill 1.3.2 — 2027-01-02

- 未知 operation、Host unknown 與狀態查詢 unavailable 全部 fail-closed，不得重用或派遣。
- 等待結果 unknown 不再誤判完成；權限重新查詢失敗清除舊授予。
- `Not archived` 不再被誤判為 Archived，原生回應也逐行驗證。
- 佇列任務保留原 Worktree 與 write_scope，重新分配不遺失隔離工作區。
- CLI verify 必須提供獨立 verifier-command，Idle 不單獨構成交付結果驗收。
- Runtime 回歸測試總數為 38 項。

## v0.3.1-experimental / swarm-it Skill 1.3.1 — 2027-01-02

- `dispatch_unknown` 與 `create_unknown` 禁止再次派遣、等待或重新分配；建立逾時保留 reservation。
- 權限授予按 operation、Project、Session 與 Workspace 綁定，舊全域 verified 紀錄不作為授權證據。
- Task ID 重用必須比對 Project ID、Repository 與契約；Session 的 Host Project ID 也須一致。
- 封存只有在 Host 明確確認 Archived 後才更新本地狀態。
- 新增五項 fail-safe 回歸測試，Runtime 測試總數為 25 項。

## v0.3.0-experimental / swarm-it Skill 1.3 — 2027-01-02

- 修正 Permission Preflight Deadlock：先建立尚未派工的 Worker Session，再查證權限；受限操作 fail-closed，不阻擋 Session 建立。
- 修正 Session Isolation Failure：以唯一 Task ID 綁定 Session、Worker 與 Workspace，不同任務不得共用執行中 Session，相同任務才可重用。
- 新增可執行 Host Adapter、Session Manager、原子狀態儲存、佇列、重複派遣防護與 Git Worktree 隔離。
- Host 並行能力未證實時自動串行；權限查詢 unavailable 時提供降級，不偽造權限證據。
- 新增 17 項離線回歸測試與 CLI 入口；實機已驗證模型、Session 建立、狀態回讀、兩工作階段同時 Running 與封存，但權限設定／查詢 API 仍未驗證。
- 保留歷史 benchmark、frozen comparator、既有 tag 與歷史結果；swarm-explore 不改寫。

## v0.2.0-experimental / local Skills 1.2 — 2027-01-02

- Publish RC2 worker-permission instructions as an experimental update; native automatic application remains unverified. RC1 prompt-level results and limitations are documented separately.
- Label both runtime Skills as 1.2; swarm-explore instructions unchanged apart from the version marker.
- Preserve Benchmark V1.2, frozen comparator bytes and all historical numerical results. No cross-framework support in this release.

## v0.1.1-experimental (candidate) — 2027-01-02

- Require explicit first-dispatch worker command approval mode selection in swarm-it, with scoped reuse only by user authorization.
- RC2: explicitly describe each observed Bionic UI option and provide a user-operated draft fallback when automated mode configuration is unverified. RC2 itself is not native-validated.
- Require verified native configuration before work starts; no defaulting to Auto Review or parent permissions. Stop on missing capability, unknown or mismatched mode; do not alter global host settings.
- Add native validation protocol. No new model/host behavior test yet.
- Preserve the existing v0.1.0 release, swarm-explore, frozen Benchmark V1.2 comparator skills and historical results.

## v0.1.0-experimental (candidate) — 2027-01-01

- Bionic-only GitHub-ready source and documentation packaging.
- No behavioral change to V2.2 Skill bytes; no new live model test.
- Includes unchanged Benchmark V1.2 and the same 12-run numerical evidence; one unrelated operational setting was omitted from the public report.
- Adds bilingual safety warnings, disclaimer, privacy review, and security reporting guidance.
- Adds manifest verification, offline CI, install and reproduction guides, and a publication checklist.
- MIT License, Copyright (c) 2027 owo0324-owo.
- Cross-framework variants are deferred to a future release and are NOT bundled here.

## V2.2 (historical)

Narrow worker preflight, direct read-only stop conditions, independent discriminating semantic validation before archive. See historical V1.2 12-run report.

## V2.1 (historical)

Native delegation and preflight, benchmark trace separation. See V1.1 historical audit bundled with V1.2.
