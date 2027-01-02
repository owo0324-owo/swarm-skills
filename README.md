# Swarm Skills

Bionic 原生 Agent 的唯讀探索與有授權的工作子代理工作流程。本版新增可執行的 Session lifecycle Runtime，不再只依賴 Skill 文字規則。

**實驗版：v0.3.4-experimental｜swarm-it 本機 Skill 1.3.4｜swarm-explore 維持歷史 1.2** · [安裝](docs/INSTALL.md) · [驗收矩陣](docs/ACCEPTANCE.md)

> **警告：實驗性 AI 子代理工作流程，不是安全沙箱。** 子代理可能誤判、修改檔案、執行指令或透過已啟用工具暴露資料。先備份、使用隔離測試專案與最小權限，並人工審查差異。未檢視候選程式前不得使用 benchmark `--run-tests`。詳見 [使用風險與免責聲明](SAFETY.md)。

## 本版重點

- **Permission Preflight Deadlock（權限預檢死結）**：改為先建立尚未派工的 Worker Session，再查證權限；建立階段不附帶 prompt，受限操作 fail-closed，不因權限預檢阻擋 Session 建立。
- **Session Isolation Failure（Session 隔離失效）**：每個獨立任務有唯一 Task ID，不同 Task ID 不共用執行中 Session；相同任務才可依契約重用。
- **可執行執行期（Runtime）**：`host.py` 提供 Host Adapter（Host 介面轉接器），`manager.py` 提供 Session Manager，`workspace.py` 提供 Git Worktree 隔離；狀態只保存身分與生命週期中繼資料（metadata）。
- **能力降級**：Host 並行能力未證實時自動串行；權限查詢 unavailable 時只阻擋受限操作；狀態不明時禁止自動重用或重試。
- **五項 fail-safe 修正**：`dispatch_unknown` 不得重送；權限按 operation 綁定；Task ID 比對 Project ID；封存須確認 Host Archived；建立逾時保留 reservation，禁止再次分配。
- **隔離反例修正**：未知 operation／Host unknown 不得繞過檢查；權限重新查詢失敗清除舊授予；`Not archived` 不誤判封存；佇列任務保留原 Worktree；CLI verify 必須提供獨立 verifier。
- **競態與身分補強**：派遣回應 unknown 或身分不符進入 `dispatch_unknown`；驗收、封存與取消有獨立中間狀態，避免覆寫執行狀態；Task／Session／Worker／Workspace 綁定不一致時禁止重用。
- **權限 generation 競態修正**：每個 Session／operation 使用 permission generation（權限版本序號），只有最新查詢結果能寫入授予；舊允許結果不得覆寫較新的拒絕。
- **CLI 隔離入口**：`allocate --repository ... --write-scope` 可自動建立 Worktree，寫入操作缺少獨立工作區時拒絕派遣；也提供 `allocate-queued` 與 `cancel`。
- **版本管理**：保留歷史 benchmark、凍結比較組（frozen comparator）與既有 tag，另立修正 Branch、Pull Request、Tag 與 Release。

## Skill 與 Runtime

| 組件 | 用途 |
|---|---|
| [swarm-explore](skills/swarm-explore/SKILL.md) | 唯讀探索；小問題直接查證，必要時才委派獨立探索。 |
| [swarm-it](skills/swarm-it/SKILL.md) | 有明確授權的工作派遣；九步生命週期、Task/Session 身分綁定、權限降級、獨立驗收與封存。 |
| [scripts/swarm_runtime](skills/swarm-it/scripts/swarm_runtime/) | 可執行的 Host Adapter、Session Manager、狀態儲存與 Worktree 分配。 |

九步生命週期為：Task Identification（任務識別）、Model Preflight（模型預檢）、Session Allocation（Session 配置）、Session Creation（Session 建立）、Permission Verification（權限驗證）、Task Dispatch（任務派遣）、Execution（執行）、Result Verification（結果驗證）、Session Archive（Session 封存）。核心原則是 **Fail-closed on restricted operations, not on session creation.**

## 安裝與使用

1. 先讀 [安全警告](SAFETY.md)，備份現有 Skill。
2. 從 `skills/` 匯入兩個完整 Skill 資料夾；`swarm-it` 的 `scripts/` 必須一併保留，才能使用 Runtime。
3. 使用 Bionic 實際註冊／匯入介面，確認名稱、檔案雜湊與啟用狀態；不要覆蓋無關設定。
4. 執行期命令列需要已驗證的 Host bridge（Host 橋接程式），並設定 `SWARM_BIONIC_TOOL_COMMAND`。目前本機 shell 沒有可直接呼叫的 `bionic_tool` 命令，因此不假設 CLI 可直接連線 Host。
5. 權限設定與查詢只有在 Host 提供可稽核介面時才自動執行；否則提供人工授權流程，不偽造證據。

離線測試：

```sh
python3 -B -m unittest tests/test_swarm_runtime.py -v
python3 -B tools/verify_release.py
python3 -B tools/privacy_check.py
cd benchmark
python3 -B -m unittest discover -s tests -v
python3 -B bench.py list --pilot
```

Runtime 命令列範例（需要先設定 Host bridge）：

```sh
PYTHONPATH=skills/swarm-it/scripts python3 -m swarm_runtime.cli capabilities --project self
PYTHONPATH=skills/swarm-it/scripts python3 -m swarm_runtime.cli models
PYTHONPATH=skills/swarm-it/scripts python3 -m swarm_runtime.cli allocate --task-id task-write --contract '隔離寫入' --repository /path/to/repo --write-scope
```

## 實機驗證狀態

- 已實際觀察到本地 NemoChonk 精確 Model ID、`models.get_info` 可用性回應、無 prompt 的獨立 Session 建立（Idle 且無訊息）、建立後狀態與模型回讀、兩個不同 Task 的 Session 同時 `Running`、完成後 `Idle`、以及封存回讀。
- 這些證據不代表權限模式已自動設定或權限 API 已驗證。Permission Configuration／Permission Inspection 在目前文件化原生介面中仍為 `unknown`；受限操作必須 fail-closed。
- Mock 測試只證明 Runtime 邏輯；實機整合與 Mock 測試分開記錄。55 項 Runtime 回歸測試已通過。完整 T01–T18 狀態見 [驗收矩陣](docs/ACCEPTANCE.md)，未執行項目不標為 PASS。
- 歷史 V1.2 benchmark 的 12 次執行與分數不變，不作為本版新 Runtime 的實機驗證。

## Repository 與隱私

正式 Repository：`owo0324-owo/swarm-skills`。不要上傳私人資料、API Key、Token、憑證、本機 Session 記錄或敏感設定；Runtime 状態檔應放在 Repository 外或由 `.gitignore` 排除。公開文件只保留去識別化的能力與測試摘要。

## 授權

採用 [MIT 授權](LICENSE)，Copyright (c) 2027 owo0324-owo。本版仍為實驗性發行，不是安全認證或穩定版保證。
