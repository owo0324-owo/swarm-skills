# Worker permission lifecycle / 工作 Session 權限生命週期

**v0.3.4-experimental**：權限預檢不再要求先取得受限操作證據才能建立 Session；建立階段不送出 prompt。核心原則是 **Fail-closed on restricted operations, not on session creation.**

## 生命週期

1. 使用者明確授權任務與修改範圍。
2. 從 Host 模型清單取得精確 Model ID。
3. 分配唯一 Task ID 與獨立 Session／Worker／Workspace。
4. 建立尚未派工的 Worker Session。
5. 建立後執行 Permission Inspection（權限查詢）；若能力 unavailable，標為 unknown，並同步更新 Task 與 Session 的權限狀態。
6. 只有適用操作通過權限檢查才 Task Dispatch（任務派遣）。
7. 獨立驗收後才 Session Archive（封存）。

## Permission generation（權限版本序號）

每個 Session／operation 保存獨立的 generation。重新查詢時先遞增 generation 並清除該 operation 的舊授予；Host 結果回傳後，只有目前 generation 能原子性寫入狀態。延遲回傳的舊結果會被拒絕，不能覆寫較新的拒絕或允許，也不能沿用舊授權。

## 受限操作

write、shell、network、delete、git_commit、git_push 等受限操作必須有 Host 可稽核的 `allowed=true` 證據；permission unknown 或 denied 時拒絕。Session 建立本身不因此阻擋，read_only 等非受限工作也可依 Host 實際狀態繼續。

## 人工授權流程

若 Host 不提供自動設定或查詢介面：

1. 使用者在正確 Project 的 Host UI 選擇 Shell 審查模式與模型。
2. 使用者確認該選擇只適用本次任務，或明確授權在相同專案／父對話重用。
3. 使用者提供可稽核的原生回讀證據，確認確切 Project／Session 與有效模式。
4. Runtime 才能將該操作標為 verified；不能把 prompt 文字、parent 模式或 UI 外觀當作權限證據。

不得修改全域設定、切回 Auto Review、提高權限或繞過 Host 拒絕來通過測試。

## 能力降級

- Permission Configuration／Inspection unknown：Session 建立與非受限工作可繼續，受限操作 fail-closed；執行中、驗收中或封存中不得重新查證並覆寫生命週期狀態。
- Concurrent Execution unknown：自動串行，資源不足進入佇列。
- Session Status Inspection unavailable：禁止自動重用 Session。
- Host bridge unavailable：CLI 回報明確錯誤，不假設命令存在。

詳細實機能力與限制見 [HOST_CAPABILITIES.md](HOST_CAPABILITIES.md)。舊版「先選模式再建立」的死結流程已移除；歷史 pilot 文件只作歷史紀錄，不代表新版已完整驗證。
