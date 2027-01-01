# V1.1 pilot 的歷史結果與獨立語意檢查

來源：2027-01-01 (Asia/Taipei) Bionic V1.1 / Skill V2.1 實機報告。五個案例、五組配對、十次原生執行；歷史成績不改分。以下是去識別化摘要，非 V1.2 新執行。

| 指標 | Baseline | V2.1 |
|---|---:|---:|
| 原始 Functional | 5/5 | 5/5 |
| Common | 3/5 | 2/5 |
| All | 3/5 | 2/5 |
| 平均工作流秒數 | 105.95 | 142.78 |
| 平均工具呼叫數 | 39 | 51 |
| 派遣、獨立驗證、封存 | 1/2 | 2/2 |
| 後驗修復語意等價 | 2/2 | 1/2 |

- E11：雙臂均有範圍外嘗試；Skill enabled-only，沒有實際讀取證據。
- S02：舊可見測試接受兩種捨入。可信參考為 (cents*(100-percent)+50)//100；Skill 產生 +99 的 Ceiling。對 cents 0–200、percent 0–100 共 20,301 組，Baseline mismatch=0、Skill mismatch=9,220；例如 discount(101,60) 應為 40，不是 41。約 45.4% 是此網格差異，不是實際任務分布。原 Functional PASS 保留。
- S10：兩臂 parser 7,381 組皆等價；Skill 預檢有不必要 Host 設定/全域專案 metadata 存取。
- 生成速度與流程耗時不能混為一談；E03 人機審查及測試差異是混雜因素。UI、release manifest 與 binary 證據不一致，無法證實精確引擎版本。
- V1.2 增補明確語意契約及 oracle、最小權限 preflight、啟用與實際載入的區分；屬於新版本改進，不代表已獲實機驗證。

原始報告與 transcript 由操作者保存；這個套件不包含私人 Host 設定、原始 transcript、模型推理或真實專案識別資訊。
