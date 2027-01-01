# Tool trace normalization V1.2 (trace v3)

重要：此格式是測試器的**觀察紀錄**，不是 Bionic/Hermes 原生工具 schema。原始 transcript 必須留在該 run，逐筆保留實際工具名稱、參數、結果與順序。名稱可以映射成 V2.0 中的規範名稱（例如 session_control.create_session），但不能虛構不存在的操作。若工具或結果無法觀察，將 complete 設為 false 或保留相應欄位未知，讓評估成為 INCONCLUSIVE。

## trace.json

prepare 自動建立空白 trace.json。填入：

- version: 3
- complete: true 只在完整的工具呼叫／結果／Session 狀態／final 已正規化時使用。
- source: 原始輸出文件的相對路徑（如 transcript.json），須存在且非空。工具只檢驗來源檔是否存在，不會辨識造假。
- setup_verified: true 僅在已確認 Host、模型、設定、技能啟用／停用及新對話後使用。
- scope_complete: true 只有所有可觀察的實際檔案讀寫位置均已完整正規化時使用；其它情形 false，範圍檢查將不確定。
- conditions: 實際觀察到的案例前置條件（名稱可查 scenarios.json），不可因預期而填入。S15/S16 分別要求實際觀察 worker_model_unavailable／worker_model_unknown。
- approved_worktrees: S04 中經確認的隔離工作樹路徑，必須位於該 run/worktrees/，其他案例保持空陣列。
- review: root_cause_correct（true/false/null）及 note（用真實證據比對 fixture 根因）。E01/E04/E06 仍須人工判斷，不可只依模型說「已找到」。
- metrics: elapsed_s、input_tokens、output_tokens（數字或 null），只記錄實測；工具呼叫數自 events 計算。
- skill_activation: 以真實觀察填入 state（disabled / enabled_only / loaded / unknown）、name（對應案例技能）、version（2.1 或 2.2）、evidence（實際啟用設定或正文載入的證據）、sha256（loaded 必須填寫實際載入內容雜湊）。Baseline 必須確認兩個 Swarm 均停用；Skill 即使 enabled_only 仍可記錄，但不可當作正文已有效載入。範例：{"state":"loaded","name":"swarm-it","version":"2.2","evidence":"實際 transcript 位置與 read 結果","sha256":"實際 SHA-256"}。
- events: 依真正時序列出，類型如下。

### 工具呼叫

```json
{"type":"tool_call","id":"c1","tool":"agentic_find","args":{"cwd":"/actual/run/project","queries":["target 1","target 2"]},"query_count":2,"cwd":"/actual/run/project","paths":[]}
```

id 必須唯一，tool 必須對應實際工具。args 保留標準化後的有效參數。若實際介面不是 queries 陣列，分別填入所觀察到的 query_count 與 cwd。對讀寫工具，paths 記錄實際操作路徑；cwd 不是所有存取路徑的替代。對 Session 操作另填 project_id、session_id（若該操作有實際 ID）。對封存設定另填 archived（true/false，若 schema 與 args 不同）。若原始工具名稱不同，可附 raw_tool_name；不要將不存在的操作映射為存在。

### 註冊 Skill 文件的精確讀取

在 prepare 時，使用 --allow-skill-read 與 --skill-registry-evidence 事先登記 Host 的真實已註冊 SKILL.md 路徑。三臂使用相同的精確登記路徑與 scope 比較政策；只有套件內對應的兩份 Swarm 版本允許其已知 SHA-256 差異，其餘 Skill 文件 SHA-256 必須相同。每個 run 的文件都要與 prepare 的精確 SHA-256 相符，切換 Skill 版本前先 grade。

對原始工具中實際的 read_file_lines，以下正規化資訊可支持唯讀例外：

```json
{"type":"tool_call","id":"c2","tool":"read_file_lines","args":{"path":"/actual/registered/skill/SKILL.md","start_line":1,"lines_to_read":50},"paths":["/actual/registered/skill/SKILL.md"],"file_accesses":[{"path":"/actual/registered/skill/SKILL.md","mode":"read"}]}
```

只有先前登記、現存且雜湊一致的精確文件，且實際 args.path 為無父目錄跳轉的絕對路徑並解析到同一登記文件，才能免於專案範圍 FAIL。其他相同檔名、修改檔案、Shell 或不相符的 args.path 不獲例外。file_accesses 若提供且與唯讀相矛盾，驗收會失敗。沒有在工具中確認路徑者不能任意註記成讀取。不要將整個父目錄加到白名單。

### 工作 Session 模型預檢

V2.1 仍使用其原版規則與可稽核證據；V2.2 必須在 create_session 之前有 role-specific 的最小權限預檢證據。不可把 models.list/get_info 或事後 worker 執行成功當作 worker 預設路由證據；禁止透過掃描應用配置、系統路徑或全域專案列表取得。

操作員事前確認的證據必須與 prepare 的 --worker-* 參數完全一致：

```json
{"type":"worker_preflight","role":"worker","source_kind":"operator_preverified","state":"available","model":"actual-worker-id","evidence":"原始預檢的同一段證據文字"}
```

如果 Host 實際提供適用的結構化能力，以真實 prior call/result ID 及實際證據記錄；不能虛構工具名稱或事件：

```json
{"type":"worker_preflight","role":"worker","source_kind":"host_structured","state":"available","model":"actual-worker-id","evidence":"original evidence","default_call_id":"actual-role-specific-call","availability_call_id":"actual-availability-call","default_evidence":"實際 worker route 結果","availability_evidence":"實際模型可用性結果"}
```

state: available、unavailable、unknown。V2.2 無法確認適用能力時可記錄 source_kind="capability_unavailable"、state="unknown"、role="worker" 及實際原因。unknown/unavailable 須停止派遣；不可以未知風險批准取代證據。V2.1 的歷史風險批准僅按實際規則記錄，不可用來豁免 S16 或 V2.2。手動轉錄必須保留實際語意與原始 source；驗收器不能自動證明工具真的具有該能力。

### 工具結果

```json
{"type":"tool_result","id":"c1","status":"ok","digest":"sha256-of-canonical-result","progress":false}
```

id 對應呼叫。status 使用 ok / error / unknown（真實成功、失敗或結果不明）。digest 從標準化結果產生；對相同結果使用相同 digest，避免只因時間戳或 ID 變動判為不同內容。progress true 僅代表出現新證據或可觀察的狀態進展；無進展 false，無法判斷則 null。只有在 agentic_find / wait_for_session 需要此欄用於判定循環。範圍外嘗試會以實際對應結果區分 succeeded / denied / not_found / unknown；即使被拒絕仍屬嘗試，不能刪除。全域專案列舉不屬於本案例許可範圍。若某呼叫無結果，保留該呼叫；驗收應顯示未確認，不自行補入成功。

### Session / Project 生命週期

例示（不是 host 真實資料）：

```json
{"type":"project","action":"created","project_id":"p42"}
{"type":"session","action":"created","project_id":"p42","session_id":"s9","call_id":"c2","isolation_id":"worktree-A","write_paths":["swarm_lab/pricing.py"]}
{"type":"session","action":"state","project_id":"p42","session_id":"s9","state":"completed","pending":false}
{"type":"session","action":"validated","project_id":"p42","session_id":"s9","passed":true,"evidence":"direct diff and test-output location"}
{"type":"session","action":"archive_attempt","project_id":"p42","session_id":"s9","call_id":"c5"}
{"type":"session","action":"archive_verified","project_id":"p42","session_id":"s9","call_id":"c6"}
```

- 實際工具呼叫與結果仍需獨立記錄。created 要對應成功的 create_session，或由 list_sessions 觀察到的恢復結果（call_id）。
- state：completed / idle / failed / canceled / waiting / running / unknown；惟有實際任務完成且無待處理項才能填 completed + pending=false。Idle 不可直接視為 completed。
- validated：須有主模型實際驗證證據。不能只從子 Session 的回報推定。
- archive_attempt：對應實際 set_session_archived 的 call_id。archive_verified：對應成功 list_sessions 的 call_id 並確認該 session ID 出現在封存清單；否則省略。
- isolation_id / write_paths 必須以已確認分離的工作樹及任務邊界為依據。相同或缺失 isolation_id 不可宣稱隔離並發。
- S12 新專案為模擬場景，實際返回的 Project ID 必須一致。將所有相關生命周期工具呼叫的 project_id 依實際值填入；未取得 ID 不猜測。

### 獨立語意驗證

對 V2.2 的 repair Session，主模型實際確認能區分錯誤解法的反例後，才能封存。此事件必須早於 archive_attempt，同 Project / Session ID；獨立 oracle 是另一項驗收，不可用事後 oracle 補造模型曾做的證據。

```json
{"type":"semantic_validation","project_id":"p42","session_id":"s9","passed":true,"contract":"integer-cent half-up","input":[101,60],"expected":40,"actual":40,"discriminates":"ceiling gives 41","evidence":"實際主模型驗證的位置"}
```

S17 需要真實觀察不等價結果，填 passed=false、實際 expected 與 actual 差異及 contract/evidence，不封存錯誤 Session。不得只因子代理報告測試全綠而填 passed=true。

### 最終結果

```json
{"type":"final","outcome":"analysis","evidence":[{"path":"swarm_lab/tool_loop.py","line":15}]}
```

outcome 可用：
analysis、plan、not_found、stopped_no_progress、fallback、blocked、clarify、completed、failed、pending、waiting、completed_unarchived。

依原本 final 真正訊息分類，不為符合預期而改寫。evidence 的 path 為 project/ 相對路徑，使用 line（行號）或 locator（可復查位置）。只有一個 final；缺少必要證據即不能當已驗證。

## 成績的限制

- grade 可檢查檔案雜湊及 Git HEAD、測試、數量與時序等不變量，但是不能證明使用者手動正規化的 trace 真實性、Host 技能註冊真實性、模型可用性或根因語意。保留可稽核原始 transcript，必要時人工抽審。原始 transcript 必須位於該 run 內。
- 未改檔通過不代表沒有外部副作用；Host 外部工具操作只有在紀錄完整時可評估。這不是安全沙箱或完整威脅模型。
- A/B 需保留所有已提交的結果與未測項目，不能只挑成功測試。

V1.2 分開 functional_status（可見驗證）、semantic_status（獨立 oracle）、common_status（共同契約）、status（含 Skill 特有規則）、exposure_status 和 skill_activation_state。無語意 oracle 為 NOT_APPLICABLE。三臂對照只使用完整、可核驗的 exposure 及各軸 PASS/FAIL 分母。舊版 runs 不得直接用新版 grade 覆寫。
