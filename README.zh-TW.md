# Swarm Skills V0.2 實驗版（本機 Skill 1.2）

> **警告：實驗性 AI 子代理工作流程，不是安全沙箱。** 子代理可能誤判、修改檔案、執行指令或透過已啟用工具暴露資料。先備份、以隔離測試專案及最小權限執行，人工審查差異；未檢視候選程式前不得使用 benchmark `--run-tests`。詳見 [使用風險與免責聲明](SAFETY.md)。

這是 Bionic 原生 Agent 的兩個獨立工作流程技能，並非模型或推論引擎。

## 安裝與用途

- **swarm-explore**：唯讀查找，簡單問題先直接閱讀，必要時才讓探索子代理分工；主模型核對關鍵證據。不負責修改。
- **swarm-it**：使用者明確授權工作子代理修改程式後，首次派遣前詢問新工作 Session 的指令審查模式、查證實際權限、預檢實際工作模型、指定修改邊界、管理工作 Session、獨立驗證語意及測試，再確認封存。

從 [skills/](skills/) 選取兩個完整 Skill 資料夾，按 Bionic 實際註冊/匯入流程安裝。已存在同名 Skill 時先備份且由使用者確認替換。參考 [安裝與使用](docs/INSTALL.md)。只有一般 LM Studio Chat 或模型 API、沒有 Bionic 原生子代理工具的情況不能直接提供完整工作流。未實測其他框架或模型。

## 版本定義

| 組件 | 版本 |
|---|---|
| GitHub 公開版 | V0.2.0 Experimental |
| 本機 Skill 版本 | 1.2 |
| 技能正文 | swarm-explore 維持 V2.2；swarm-it 新增權限選擇（尚未實機驗證） |
| Benchmark | V1.2 原版 |
| 實機報告 | V2.2 12 次歷史記錄（公開報告已去識別化），不冒充 V0.2 新實測 |
| 跨框架 | 留待未來獨立適配，不包含在本版 |

本版（沿用 RC2 正文）新增 swarm-it 工作 Session 指令審查模式選擇與四種模式的簡短解釋；無法證明原生自動套用時，可提供由使用者在新草稿手動設定後自行送出的工作提示（不是自動派遣）：首次實際派遣前詢問，已有可信明確選擇才可沿用，不自行切成 Auto Review。只有 Host 能在工作開始前套用並查證所選模式才派遣；否則停止。原歷史 benchmark 與 V2.2 比較組保留，不將歷史測試視為新版驗收。詳見 [權限選擇規則](docs/WORKER_PERMISSIONS.md)。

## 實測摘要

12 次原生執行、4 組完整三臂配對（E01 三組與 S02 一組）。
功能 12/12 PASS；All 11/12 PASS；三次 S02 獨立語意驗收皆 20,307 組零差異。E01 平均耗時 Baseline 43.431 秒、V2.1 50.322 秒、V2.2 52.216 秒；平均工具呼叫 23.67、20.33、19.00。S02 三臂修復等價，V2.2 額外做獨立語意反例驗證，耗時較長。Baseline 的 All FAIL 是沒有遵從工作 Session 與封存契約，不是程式修復錯誤。

E01 有一次僅靜態驗證，其他有執行 regression。原本的 45 次計畫只完成 12 次，剩下 33 次不必為此候選包重跑；E03、E11、S10、S17、S18 等仍未實測。沒有證明多代理並行加速、安全認證、所有任務更正確或速度普遍提升。詳見 [去識別化歷史報告](results/v1.2-bionic-12runs/REPORT.md)。

## 驗證本機套件

```sh
python3 -B tools/verify_release.py
python3 -B tools/privacy_check.py
cd benchmark
python3 -B -m unittest discover -s tests -v
python3 -B bench.py list --pilot
```

這些都是測試器或封裝驗證，不會自動呼叫模型。原始 12 次報告之公開候選內容已去識別化；勿上傳原始 transcript、私人設定、Session ID、模型推理或權重。

## 開源發布

採用 [MIT 授權](LICENSE)，署名為 owo0324-owo（2027）。本版本為實驗性發行候選，不是穩定版本或安全認證。[發布前確認清單](docs/PUBLISH.md)・[安全漏洞回報](SECURITY.md)。本專案是獨立社群專案，與 Bionic、LM Studio 或模型／引擎提供者無官方隸屬或背書關係。

[RC1 pilot / RC2 limitations](docs/WORKER_PERMISSION_PILOT_2027-01-02.md)
