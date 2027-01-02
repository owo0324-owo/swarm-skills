# T01–T18 acceptance matrix / 完整驗收矩陣

狀態定義：PASS 表示該項有可稽核執行證據；PARTIAL 表示部分範圍已驗證但完整契約未通過；NOT_RUN 表示尚未執行。Mock 測試與實機 Host 測試分開標示。

| ID | 驗收項目 | 狀態 | 執行證據 |
|---|---|---|---|
| T01 | 本地模型可用性預檢 | PASS（離線＋實機） | models.list／get_info 取得精確本地 Model ID；Runtime 精確比對測試通過。 |
| T02 | 建立獨立 Worker Session | PASS（實機） | 原生 create_session 不附帶 prompt 成功回傳獨立 Session；回讀為 Idle 且沒有訊息。 |
| T03 | Session 建立後驗證實際權限 | PARTIAL | 已驗證建立後模型與狀態回讀；Permission Inspection unavailable，實際權限模式未能完整驗證。 |
| T04 | 權限不足時正確限制操作 | PARTIAL（離線 PASS，實機 NOT_RUN） | Fake Host 測試 write 在 permission unknown 時被拒；未嘗試未授權的實機寫入。 |
| T05 | 不同任務使用不同 Session | PASS（離線＋實機） | 兩個 Task 建立不同 Session，並同時觀察 Running。 |
| T06 | 同一任務可延續原 Session | PASS（離線＋實機） | send_prompt 後原 Session ID 不變；Runtime 重用測試通過。 |
| T07 | 多 Worker 真實並行執行 | PASS（實機，限定本次） | 兩個不同 Session 同時顯示 Running；離線容量與降級測試也通過。 |
| T08 | Host 缺少權限 API 時合理降級 | PASS（離線＋限定實機） | unknown 時只阻擋受限操作；實機唯讀派遣成功，不宣稱權限已驗證。 |
| T09 | Permission Preflight Deadlock 不再發生 | PASS（離線＋實機） | 建立事件先於權限查詢；分配階段不送 prompt，實機無提示 Session 可建立。 |
| T10 | 既有功能 Regression Test | PASS（離線） | 原 benchmark evaluator self-tests 與 release 檢查另行執行；結果見最終報告。 |
| T11 | 防止 Duplicate Dispatch | PASS（離線） | 執行中與 dispatch_unknown 重複派遣都被拒，Host send 次數維持 1；實機重複派遣 NOT_RUN。 |
| T12 | 防止 Stale Session Reuse | PASS（離線） | 封存 Session 不重用；Host 已封存或狀態不明時拒絕自動重用。 |
| T13 | 防止 Race Condition | PASS（離線） | 同 Task 並行分配只有一個建立勝出；permission generation 雙線程競態測試確認舊允許不得覆寫新拒絕。 |
| T14 | Worker 資源不足時正確排隊 | PASS（離線） | 容量不足進入 queued，不建立額外 Session；未知並行能力降為串行。 |
| T15 | Session Archive 與狀態一致性 | PASS（離線＋實機） | 只有 result_verified 且 Host 明確回傳 Archived 才更新本地狀態；實機 archived 清單回讀一致。 |
| T16 | Task、Session、Worker Identity 正確綁定 | PASS（離線） | 四種 ID 的唯一性與 Task 綁定測試通過；實機只觀察 Host ID，不宣稱完整 Runtime 連線驗證。 |
| T17 | Bionic Host 實際整合測試 | PARTIAL（實機限定範圍） | 直接原生 create、model、read、send、wait、archive 有證據；Idle Session 的 interrupt 回傳 Interrupted 但回讀仍 Idle，取消未完整驗證；CLI bridge 端到端與權限 API 未完成。 |
| T18 | 正式安裝版本 Smoke Test | PASS（安裝後限定 Smoke） | 官方 skill.install 成功；安裝路徑的 SKILL.md／manager.py hash 與候選版一致，並實際執行 allocate → verify_permissions(write) → dispatch(write)，send 次數為 1。此為安裝後邏輯 Smoke，不代表實機權限 PASS。 |

## v0.3.1 fail-safe 回歸

- 25 項 Runtime 測試通過，包括不明派遣重送、操作權限隔離、跨 Project Task 重用、Archived 回傳確認與建立逾時防重複 Worker。
- 舊全域 verified 紀錄會被忽略，不作為任何操作的授權證據。

## v0.3.2 隔離反例回歸

- 38 項 Runtime 測試通過，覆蓋未知 operation、Host unknown、等待 unknown、權限重新查詢失敗、Not archived、佇列 Worktree 保留及 CLI 獨立 verifier。
- Host 狀態查詢能力 unknown 也禁止重用或派遣。
- CLI verify 必須提供 verifier-command；Idle 不單獨構成交付結果驗收， artefact hash 只做完整性檢查。

## v0.3.3 競態、身分與 CLI 回歸

- 54 項 Runtime 測試通過；歷史 benchmark 52 項測試通過。
- 新增回歸測試在修正前已重現失敗：無 prompt 建立、unknown 派遣回應、身分不一致重用、dispatching 期間等待／驗收、封存期間重送、CLI Worktree 分配、能力硬編碼、權限狀態覆寫、封存取消與顯式雲端授權。
- 修正後同組測試全部通過；這些是離線可執行證據，不替代實機 Host 整合。
- 實機無 prompt Session 建立回讀為 Idle 且沒有訊息，封存後可從 archived 清單回讀；不包含 Session ID 或 transcript。

## v0.3.4 permission generation 競態回歸

- 55 項 Runtime 測試通過；歷史 benchmark 測試另行執行，不與本版實機權限驗證混同。
- 雙線程測試先讓舊查詢延遲回傳 `allowed=true`，再讓較新查詢回傳 `allowed=false`。修正前實測最終狀態為 `permission_verified`，修正後維持 `permission_denied`，generation 為 2，且寫入派遣被拒。
- 這是離線可執行證據；目前 Host 沒有可稽核的 Permission Inspection 回應，不能標為實機權限 PASS。

## 實機證據保存與隱私

實機 Session ID、原始 transcript 與本機狀態檔保留在本機，不進入 GitHub。公開文件只保留能力狀態與去識別化摘要。完整最終報告會列出未完成項目與 Rollback 方法。
