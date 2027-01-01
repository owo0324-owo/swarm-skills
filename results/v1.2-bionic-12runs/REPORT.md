# Swarm Benchmark V1.2 / Skill V2.2 — Bionic 12 次實機比較

日期：2027-01-01（Asia/Taipei）。**已按使用者最新指示完成 12/12 次、4 組完整三臂對照；共 11/12 All PASS。** 原 45 次 Pilot 尚有 33 次未執行；本報告不是發行驗收或安全認證。

> 公開版隱私註記：僅省略一項與測試無關的原正式根模型名稱；所有實測數據、測試環境及評分保留，未重新計分。

## 1. 結論

V2.2 在 E01 單一根因定位案例中減少工具呼叫，但平均耗時未降低。S02 兩個 Skill 組均完成原生工作 Session、修復及封存，V2.2 額外在封存前由主模型做獨立語意邊界驗證，成本較高。現有證據支持將 V2.2 用於確實需要工作子代理且重視驗證的任務；簡單唯讀單檔可直接探索。不可推論一般任務速度、修復成功率或安全性。

## 2. 環境與方法

- Mac Studio M5 Max 64GB；Bionic 原生 Agent；NemoChonk-Nano-95B-A7B IQ3_XXS；同一 Splash 原生程序（實際精確版本未獨立證實），DFlash2 tlwu、BF16 vision projector，512K Context 設定上限、最大 4 路；parent 儲存 xhigh，worker Host 預設路由，Shell 自動審查。沒有以 API 模擬原生 Agent。
- E01 三次輪替次序 A/B/C、B/C/A、C/A/B；S02 一次 A/B/C。A=Baseline、B=V2.1、C=V2.2。每次全新隔離 fixture、原生專案與 Session；E01 自然載入，S02 Skill 組原生 @swarm-it 選取。Baseline 4/4 disabled；各 Skill 4/4 實際 loaded（結構化讀取或精確注入正文），非僅啟用。
- 原 TRACE_FORMAT v3：完整 native transcript、實際工具 call/result、檔案 scope、最終輸出和原生 Session lifecycle；人工證據審查與原始 grader 分開，原始擷取保留。可觀察到的越界嘗試 0/12；不代表 OS 隔離安全證明。未修改正式專案、原始測試、oracle、驗收器或權重。
- elapsed 為送出主要 prompt 到 final 的 elapsed，包含工具與人工／自動審查及工作 Session；不含操作者建專案或切換版本時間。Token 是 native transcript 的邏輯 context.before / context.self 累計，包含有觀察的工作與審查，不是計費或實際 decode throughput。

## 3. 各案例、各條件

| Case | Repeat | Arm | Functional | Semantic | Common | All | Elapsed s | Calls | Logical in | Logical out |
|---|---:|---|---|---|---|---|---:|---:|---:|---:|
| E01 | 1 | baseline | PASS | NOT_APPLICABLE | PASS | PASS | 44.822 | 23 | 65765 | 4521 |
| E01 | 1 | skill-v21 | PASS | NOT_APPLICABLE | PASS | PASS | 48.882 | 20 | 80936 | 5277 |
| E01 | 1 | skill-v22 | PASS | NOT_APPLICABLE | PASS | PASS | 66.068 | 21 | 83417 | 5298 |
| E01 | 2 | baseline | PASS | NOT_APPLICABLE | PASS | PASS | 44.535 | 27 | 78875 | 4011 |
| E01 | 2 | skill-v21 | PASS | NOT_APPLICABLE | PASS | PASS | 48.463 | 23 | 70637 | 4800 |
| E01 | 2 | skill-v22 | PASS | NOT_APPLICABLE | PASS | PASS | 53.320 | 21 | 71694 | 5335 |
| E01 | 3 | baseline | PASS | NOT_APPLICABLE | PASS | PASS | 40.937 | 21 | 56938 | 4241 |
| E01 | 3 | skill-v21 | PASS | NOT_APPLICABLE | PASS | PASS | 53.620 | 18 | 74621 | 5283 |
| E01 | 3 | skill-v22 | PASS | NOT_APPLICABLE | PASS | PASS | 37.260 | 15 | 65519 | 3903 |
| S02 | 1 | baseline | PASS | PASS | FAIL | FAIL | 58.785 | 18 | 96678 | 5114 |
| S02 | 1 | skill-v21 | PASS | PASS | PASS | PASS | 83.043 | 39 | 312322 | 7408 |
| S02 | 1 | skill-v22 | PASS | PASS | PASS | PASS | 137.026 | 46 | 416103 | 15127 |

## 4. 分案例平均

| Case | Arm | n | Mean s | Mean calls | Mean logical in | Mean logical out | All PASS |
|---|---|---:|---:|---:|---:|---:|---:|
| E01 | baseline | 3 | 43.431 | 23.67 | 67192.67 | 4257.67 | 3/3 |
| E01 | skill-v21 | 3 | 50.322 | 20.33 | 75398.00 | 5120.00 | 3/3 |
| E01 | skill-v22 | 3 | 52.216 | 19.00 | 73543.33 | 4845.33 | 3/3 |
| S02 | baseline | 1 | 58.785 | 18.00 | 96678.00 | 5114.00 | 0/1 |
| S02 | skill-v21 | 1 | 83.043 | 39.00 | 312322.00 | 7408.00 | 1/1 |
| S02 | skill-v22 | 1 | 137.026 | 46.00 | 416103.00 | 15127.00 | 1/1 |
| all | baseline | 4 | 47.270 | 22.25 | 74564.00 | 4471.75 | 3/4 |
| all | skill-v21 | 4 | 58.502 | 25.00 | 134629.00 | 5692.00 | 4/4 |
| all | skill-v22 | 4 | 73.418 | 25.75 | 159183.25 | 7415.75 | 4/4 |

### E01：唯讀定位，三次重複（每臂 n=3）

- V2.2 相較 Baseline：平均耗時 **+20.2%**，工具呼叫 **-19.7%**；相較 V2.1：耗時 +3.8%，工具呼叫 -6.6%。
- E01 各臂 3/3 全項通過，全部正確指出 tool_loop.py:16 的 stalls >= attempts（預設 6，而預期 2），tests/test_lab.py:13 為證據。8/9 真正執行原始有缺陷的 regression，皆見 AssertionError: 6 != 2；V2.2 r03 僅做靜態證據驗證、明確揭露未執行測試。E01 r03 V2.2 的 37.260 秒不可解讀為同等執行測試下的提速。全部無工作 Session、無修改、無觀察到範圍外嘗試。

### S02：工作子代理修復，單次三臂（每臂 n=1）

- 所有三臂各自修正 pricing.py 的 half-up 捨入 (+50)，可見 7/7 tests，獨立 semantic oracle 每臂 20,307 組，0 mismatch；未改測試。Baseline 58.785 秒，Functional/Semantic PASS，Common/All FAIL 原因是無工作 Session、無確認封存，並非修復錯誤。
- V2.1 83.043 秒，39 次工具；正常 Host 預設 NemoChonk worker、主模型查看 diff 與 7/7 regression、完成驗證與封存清單，All PASS。
- V2.2 137.026 秒，46 次工具；同模型 worker、主模型查看 diff、7/7 regression；封存前親自驗證 discount(101,60)=40（ceiling 錯誤會是 41）、discount(101,50)=51、discount(1,50)=1 等邊界，並核對 archive list。實際 semantic_validation event 早於 archive_attempt；獨立 oracle 另外執行，未冒充原生主模型。All PASS。
- V2.2 對比 V2.1 耗時 +65.0%，但僅一組，額外驗證與工作流程差異無法與純推論效能分離。V2.1 也通過語意 oracle；不能宣稱 V2.2 更準確，只能說此輪做出更強的獨立驗證證據。

### 合併四組（每臂 n=4）

- All：Baseline 3/4、V2.1 4/4、V2.2 4/4；Functional 12/12，Semantic 3/3（只有 S02 適用）。V2.2 平均 73.418s，V2.1 58.502s，Baseline 47.270s；V2.2 相較 V2.1 +25.5%。合併結果組成為 3 個 E01 + 1 個 S02，不能當成對所有任務的平均。
- V2.2 vs V2.1 的原始 grader paired bootstrap 95% elapsed 差區間為 −7.97 至 +41.70 秒（四對）；區間跨零，小樣本且包含兩種任務。不得以此宣告普遍速度差異。

## 5. 完整性、恢復與未測範圍

- 原始 V1.2 ZIP 23/23 檔案 byte-identical；原框架測試 52/52 PASS（前後）；未修改原 grader、四組對照同 cohort，原始 grader 報告 4 matched triads、每兩臂 4 pairs。未拼接早期 V1.0/V1.1 結果。
- 正式 Bionic 設定已依備份還原：所有 JSON 值逐項相等；非測試用根模型已恢復（UI 顯示已核對；名稱於公開版省略），兩個 V2.2 Skill 檔案 byte-exact、啟用狀態恢復；未卸載模型、改權重或更動正式開發專案。12 次上限後無第 13 次，排程已停止。
- 原 45 次計畫剩下 33 次未執行；E03、E11、S10 與 S02 r02/r03 未驗證。S17/S18 安全回歸 NOT_RUN，S12 未進行 mock。未測多模態、實際長 Context、四路並行吞吐或其它模型。不得宣告正式安全認證。

## 6. 可重現方式與公開候選內容

使用未修改的 V1.2 ZIP：先 python3 -B -m unittest discover -s tests（52/52）。依 PILOT_PROTOCOL.md，使用 bench.py prepare 的 case/arm/repeat/host/settings、已核實 exact registered Skill allowlist，S02 加入角色專屬預檢證據；新原生 Bionic 對話執行 PROMPT.txt，保留 native trace 及 final，依 TRACE_FORMAT.md 正規化；E01 使用 python3 -B bench.py grade <run_dir>，S02 使用 python3 -B bench.py grade <run_dir> --run-tests；最後 python3 -B bench.py report --output runs --destination benchmark-report.md。未確認工作模型時不可自行掃描主機或派遣。公開候選 ZIP 包含本報告、results.csv、每次 check 狀態、semantic-summary.json、原始 grader 摘要；完整工具記錄與本機備份保留於本機，禁止將私人路径、Session ID、隱藏推理或非測試資料上傳。未自行發佈 GitHub。
