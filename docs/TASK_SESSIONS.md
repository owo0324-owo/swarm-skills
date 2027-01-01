# Task allocation and scheduling / 任務分配與排程

## 身分契約

- **Task ID（任務識別碼）**：每個獨立交付目標或獨立驗收契約一個唯一 Task ID。
- **Session ID（工作階段識別碼）**：Host 實際回傳的 Worker Session；不同 Task ID 不得共用執行中的 Session。
- **Worker ID（工作者識別碼）**：Runtime 分配的獨立工作者身分，不能用模型名稱代替。
- **Workspace ID（工作區識別碼）**：綁定 Task 的工作區；寫入任務必須使用獨立 Worktree 或其他隔離機制。

同一 Task ID 只能在目標、行為契約、修改範圍與驗收條件一致時重用。契約雜湊不同時必須拒絕，不能把新任務附加到舊 Session。封存 Session 不進入可用池，已封存任務也不能自動分配新 Session。

## 九步生命週期

1. Task Identification：建立 Task ID 與契約雜湊。
2. Model Preflight：從 Host 模型清單取得精確 Model ID。
3. Session Allocation：綁定四種 ID，資源不足時進入佇列。
4. Session Creation：先建立尚未派工的 Session。
5. Permission Verification：建立後查證權限；API unavailable 時標為 unknown。
6. Task Dispatch：只有適用操作通過權限檢查才派遣。
7. Execution：保留 Host 實際狀態。
8. Result Verification：主模型獨立驗證語意、diff 與測試。
9. Session Archive：驗收後封存並查證狀態一致。

核心原則：**Fail-closed on restricted operations, not on session creation.**

## 並行、佇列與競態

- 保留最多兩個 Worker 的上限；Concurrent Execution（並行執行）未證實時自動降為串行。
- 不同任務資源不足時進入 `queued`，不把任務塞進舊 Session。
- 分配使用 reservation 與原子狀態檔；同 Task 同時分配只會有一個建立勝出。
- 派遣使用 dispatch_count 與狀態轉換；執行中重複派遣會被拒絕。
- Session Creation 或 Task Dispatch 回應不確定時保留 `create_unknown`／`dispatch_unknown`，禁止自動重試。
- 相同 Repository 的並行寫入任務必須傳入 `GitWorktreeAllocator` 建立的 WorkspaceRecord；Runtime 會拒絕缺少獨立工作區的寫入任務。

## 實機觀察範圍

本版已觀察到兩個不同 Task 的 Session 同時 Running、相同 Task 延續後仍使用原 Session ID，以及封存後可從封存清單回讀。這些觀察不代表權限模式已自動設定，也不替代語意驗收。
