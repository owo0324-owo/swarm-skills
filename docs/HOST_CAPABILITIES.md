# Bionic Host capability evidence / Bionic Host 能力證據

本文件只記錄本次實機觀察的能力範圍，不包含 Session ID、對話內容、本機路徑或私人設定。

| 能力 | 實機狀態 | 證據與限制 |
|---|---|---|
| Session Creation | supported（本次觀察） | 成功以無 prompt 參數建立獨立 Worker Session；回讀為 Idle 且沒有訊息，確認建立階段未派工。 |
| Model Selection | supported（本次觀察） | 建立時指定本地 NemoChonk 精確 Model ID，回讀模型一致；也成功呼叫 set_session_model。 |
| Permission Configuration | unknown | 文件化原生介面沒有可稽核的建立前權限參數；不假設或編造 enum。 |
| Permission Inspection | unknown | read_session 回讀 Status、Model、Reasoning，但沒有實際權限證據欄位。 |
| Task Dispatch | supported（本次觀察） | send_prompt 成功送出同 Task 延續提示，原 Session ID 不變。 |
| Session Status Inspection | supported（本次觀察） | read_session 與 list_sessions 回報 Running、Idle 與 Archived。 |
| Session Cancellation | unknown（實機結果不完整） | 對 Idle 測試 Session 呼叫 interrupt 回傳 Interrupted，但回讀仍為 Idle；不將呼叫成功視為取消已確認。 |
| Session Archive | supported（本次觀察） | 封存成功，並從 archived 清單回讀。 |
| Concurrent Execution | supported（本次觀察） | 兩個不同 Task 的 Session 同時顯示 Running；不推論所有模型或負載都能並行。 |
| Model Listing | supported（本次觀察） | models.list 回傳本地 NemoChonk 精確 Model ID；models.get_info 成功回應，Runtime 才標為 available。 |

## 能力偵測實作

- `bionic_capabilities()` 預設所有能力為 `unknown`，不硬編碼為 `supported`。
- `detect_capabilities` 只執行模型清單／可用性與 Session 清單等唯讀探測；探測成功才升級相關能力。
- 建立、派遣、取消與封存仍須依實際原生回應確認，unknown 不代表已驗證，也不代表必須阻擋 Session 建立。
- CLI 會先執行唯讀能力探測；狀態查詢未證實時，自動重用與派遣 fail-closed，並保留明確降級說明。

## 降級契約

- Permission Inspection unknown：Session 建立與唯讀派遣可繼續；write、shell、network、delete、git_commit、git_push 等受限操作必須 fail-closed。
- Concurrent Execution unknown：Session Manager 自動降為單一執行槽，其餘任務進入佇列。
- Session Status Inspection unavailable 或 unknown：禁止自動重用 Session，避免 stale reuse；CLI 的唯讀探測成功後才允許依實際狀態派遣。
- Host bridge unavailable：CLI 明確回報錯誤，不假設 shell 上有 bionic_tool，也不繞過 Host 安全機制。

實機權限設定／查詢的完整端到端測試尚未完成，因此相關驗收項目只能標為 PARTIAL 或 NOT_RUN。Session Cancellation 目前只有離線回歸測試，尚未宣稱實機取消 PASS。
