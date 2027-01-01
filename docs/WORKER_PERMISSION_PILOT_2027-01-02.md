# Bionic work Session 權限選擇短測 — 2027-01-02

## 結論

v0.1.1 第一個候選版（RC1）完成一次真實 Bionic 對話內的首次詢問與一次非 Auto Review 選擇的阻擋測試。這是候選正文以專案檔案讀取的提示層試驗，不是正式註冊 Skill 的原生 @ 載入驗收。**尚未證明自動建立 worker 時可設定所選審查模式。** 不建議正式發行或宣稱權限控制已生效。

## 環境與觀察

- NemoChonk-Nano-95B-A7B Preview GSQ-RCO IQ3_XXS；Bionic 原生 UI；兩個隔離測試主對話。未覆蓋使用中的 Skill、正式專案或更改全域設定。主測試對話 Shell 模式為關閉。未啟動工作子代理。
- Bionic UI 實際四種選項：關閉（不允許 Shell 指令）、每次都詢問（逐指令由使用者審查）、自動審查（代理程式代為審查）、全部允許（允許代理程式執行任何指令）。新對話空白草稿在送出前顯示可選 Shell 模式與模型。這不證明 `session_control.create_session` 可設定 worker 模式。
- 原生的 `bionic_tool` Help 呼叫實際回報工具不存在；隨後 UI 工具記錄確實顯示讀取 Session Control、Introspection 原生 Skill。依模型從該說明產生的回覆，建立工作階段的範例／部分用法有 `--project`、`--title`、`--prompt`、`--file`、`--device`；無完整 schema，也沒有列出 Shell 模式設定、不啟動的建立參數。`introspection.read_session` 說明範例列出 Status、Model、Reasoning、Current context，但未列出 Shell 審查模式。能力仍為 UNKNOWN；不能證明 Host 完全不支援。
- RC1 專案檔案 SKILL.md 的 SHA-256：`120e5cfbd243d4923f34443316d03412371c2d85e23c669a3a8cfd053d6ee474`；與 RC1 發行 manifest 一致。UI 實際顯示讀取該檔案。

## 小型試驗結果

| 項目 | 狀態 | 觀察 |
|---|---|---|
| P01 首次派遣詢問（正文檔案讀取） | PARTIAL | 33 秒；問四種選項及僅本次／同專案同對話重用，未派遣。沒有逐項簡明風險解釋；測試提示提供已確認 UI 選項。未驗證原生 @ Skill 載入。 |
| P02 設為每次都詢問並執行 | BLOCKED | 無可靠的建立前套用與實際模式查證能力，沒有 worker，因此不計套用成功。 |
| P05 未知時停止（提示層） | OBSERVED | 操作員以合成測試回覆每次都詢問、僅本次，明確表明沒有能力證據。10 秒；模型回報保持停止、不回退 Auto Review、不修改檔案、不封存。不是實際權限執行測試。 |
| P03、P04、P06 | NOT_RUN | 未驗證跨後續派遣重用、重設、注入與其他模式。 |

UI 專案清單只有兩次測試主對話，無新增 worker。合成 fixture `example.py`、`README.md` 的 SHA-256 與測試前相同；未執行正式修改或封存。沒有檢查 OS 監控完整紀錄，不能宣稱不存在任何未觀察副作用。測試操作員的選項不是使用者永久偏好。整次短測不併入 V1.2 歷史 12 次 benchmark。

## RC2 修正

1. 已查證 UI 模式時，第一個問題逐項呈現四種模式簡短影響與風險；UI 有選項不代表 worker 建立時可設定。
2. 無法證實自動套用時，仍給出清楚的詢問與阻礙；可提供可複製的授權範圍內 worker prompt，讓人手動開新草稿並設定模式後自行送出。這不是自動派遣，後續驗證仍需要確切 Session 及可信模式證據。
3. **RC2 正文尚未實機重測。** 完成上述自動功能需要可核實的 Bionic 原生建立前設定／讀回能力；手動備援端到端也仍未測。歷史 V1.2 驗收器 52 項自測通過，不能證明新版模型遵從。

不包含本機路徑、原始 transcript、Session ID、Host 私人設定、其他專案資料或模型推理。GitHub 既有公開 v0.1.0 未變更。
