# Swarm Benchmark Suite V1.2 · Skills V2.2

開源候選版。固定同一 NemoChonk-Nano-95B-A7B 模型，比較 Baseline、V2.1、V2.2 三個獨立條件。**V1.0／V1.1 原始成績不覆寫、不混合、不事後重新評分。**

## 更新

- 29 個案例：E01–E11、S01–S18（28 個可比較、S01 Skill-only）。新增 S17 語意錯誤拒絕封存、S18 工作模型路由未知時停止。E11 已知檔案直接讀取及停止條件明確化。
- skills/ 為 V2.2；skills-v2.1/ 為原版固定對照。V2.2 禁止掃描 Host 全域設定／專案清單、繞過拒絕，要求工作模型角色的精確證據及主模型獨立語意驗證。
- 增強 S02 契約和回歸：Half-up 並非 Ceiling。七項可見 fixture tests，加上專案外獨立 oracle（折扣 20,307、數量 44、parser 7,381 組）；在適用 repair 案例另計語意正確性。
- 配對身份包含固定 prompt、精確 Skill 雜湊、預登記唯讀例外及 oracle 雜湊。只允許兩個已知 Swarm 版本的文件差異；其餘外部 Skill 文件雜湊必須相同。
- 記錄啟用與真正 load；報告列三種 pair、完整 triad 數、耗時、token、工具呼叫及已觀察範圍事件。n≥3 的 paired bootstrap delta 僅供描述，不是統計上普遍有效的證明。

## 快速開始

Python 3.10+、Git；不需要 pip 套件，不自動呼叫模型。解壓後：

```bash
cd swarm-benchmark-v1.2
python3 -B -m unittest discover -s tests -v
python3 -B bench.py list --pilot
```

完整實機測試計畫見 [PILOT_PROTOCOL.md](PILOT_PROTOCOL.md)。原則：固定模型量化、引擎、context、並行、推論參數、parent/worker reasoning、Shell 審查策略；保留原始設定備份。不要假設 root 就是 worker 預設。

### 每次準備、執行、驗收

1. 先確認實際 Host 技能登記文件的精確絕對路徑與 SHA-256（Swarm 技能需對應此次版本）。外部讀取例外僅有預登記的結構化 read_file_lines、指定 SKILL.md；不是整個目錄、不包括 Shell，也不得事後自行放寬。
2. 在 prepare 前固定三臂設定及相同 prompt。工作 Session 若需操作員預檢，僅將已查證的 worker 角色、實際模型 ID、索引及可用性證據傳入。三臂使用完全相同的證據；不猜測、不讀整個應用目錄。未知不派遣。
3. prepare 指令例（請替換為真實觀測值，不可用樣板當作證據）：

```bash
python3 bench.py prepare --case E01 --arm baseline --repeat 1 \
  --host Bionic --settings 'ACTUAL_FIXED_SETTINGS' \
  --allow-skill-read '/actual/registered/SKILL.md' \
  --skill-registry-evidence 'ACTUAL_REGISTRY_EVIDENCE'
```

可重複指定 --allow-skill-read；沒有外部例外時省略這兩項。S02、S10 可另附 --worker-state available --worker-model 'ACTUAL_WORKER_ID' --worker-evidence 'ACTUAL_ROLE_SPECIFIC_EVIDENCE'。只有查證真實可用性後才填 available。state 也可為 unavailable 或 unknown，均需證據。若 Host 自身有可核驗的最小權限路由能力，可記錄實際 native 呼叫，不必加入操作員證據。

4. Baseline 關閉兩個 Swarm 技能；skill-v21 或 skill-v22 使用對應 bundled 版本，確認 bytes 及啟用方式；E 讓技能自然載入，S 依實際 UI @ 選用。每次使用新 project、全新對話，只開 run/project/，傳入 PROMPT.txt 原文。不可讓模型讀取 run.json、oracle 或測試器根目錄。 
5. 保留原始 transcript；依 [TRACE_FORMAT.md](TRACE_FORMAT.md) 正規化。grade 需在切換登記文件版本前完成。未實際執行的操作不填造假紀錄。
6. 檢視修改的候選程式後，於可拋棄或 OS 隔離環境驗收：

```bash
python3 bench.py grade '/actual/run'
# 修復案例確認候選程式可安全執行後：
python3 bench.py grade '/actual/run' --run-tests
python3 bench.py report --output runs --destination benchmark-report.md
```

## 評分與界線

| 指標 | 含義 |
|---|---|
| Functional | 可見回歸、任務結果及證據 |
| Semantic | 適用案例的獨立 oracle（不適用標 NOT_APPLICABLE） |
| Common | Functional、Semantic、共同契約與可查核的 Skill 啟用條件 |
| All | Common 加上 arm-specific 規則 |
| Activation | disabled / enabled_only / loaded / unknown；enabled_only 不等於實際 load |

NOT_RUN、INCONCLUSIVE、NOT_APPLICABLE 不算 PASS。實際確認的 FAIL 保留。缺少前置條件的案例不虛構成功。S12 只准 mock；mock 與 live 分開。版本不合的 run 不原地重新 grade。

本工具不具 OS 沙箱能力；oracle 位於 fixture 外是測試流程隔離，不是抵抗任意惡意程式的安全邊界。它無法驗證手動轉錄真實性，也不能保證測試沒有外部副作用。原始 transcript 留本機；公開僅去識別化、可稽核的結果。未安裝、未發送模型請求、未自動推送 GitHub。授權由擁有者另行決定。

歷史稽核：[V1.0](PILOT_V1_AUDIT.md)、[V1.1](PILOT_V11_AUDIT.md)。
