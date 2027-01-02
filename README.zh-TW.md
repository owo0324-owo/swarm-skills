# Swarm Skills V0.3 實驗版

> **警告：實驗性 AI 子代理工作流程，不是安全沙箱。** 先備份、使用隔離測試專案與最小權限，並人工審查差異。詳見 [使用風險與免責聲明](SAFETY.md)。

本版的 `swarm-it` 本機 Skill 為 1.3.4，公開套件為 `v0.3.4-experimental`；`swarm-explore` 維持歷史 1.2，benchmark 與歷史結果不改寫。

## 主要修正

- 先建立尚未派工且不附帶 prompt 的 Worker Session，再查證權限，避免 Permission Preflight Deadlock。
- 每個獨立任務使用唯一 Task ID，不同 Task ID 不共用執行中 Session；相同任務才可重用。
- 新增可執行 Host Adapter、Session Manager、原子狀態儲存、佇列與 Git Worktree 隔離。
- 受限操作缺少權限證據時 fail-closed；Session 建立與非受限工作不因此阻擋。
- 修正不明派遣重送、跨操作權限誤用、跨 Project Task 重用、未確認 Archived 就更新本地狀態，以及建立逾時後重複分配。
- 進一步修正未知 operation／Host unknown、權限重新查詢失敗、Not archived、佇列 Worktree 遺失，以及 CLI 只看 Idle 的驗收問題。
- 補強派遣回應、驗收、封存與取消的競態保護，並統一 Task／Session 權限狀態。
- 每個 Session／operation 加入 permission generation（權限版本序號），防止延遲回傳的舊權限結果覆寫較新的拒絕。
- CLI 新增 Repository／Write-scope Worktree 分配、佇列重新分配與取消入口；55 項 Runtime 回歸測試通過。
- Host 並行能力未證實時自動串行；權限 API unavailable 時提供明確降級，不偽造權限證據。

詳細使用契約與九步生命週期請見 [README.md](README.md) 與 [swarm-it](skills/swarm-it/SKILL.md)。安裝請見 [docs/INSTALL.md](docs/INSTALL.md)，完整驗收狀態請見 [docs/ACCEPTANCE.md](docs/ACCEPTANCE.md)。

## 離線驗證

```sh
python3 -B -m unittest tests/test_swarm_runtime.py -v
python3 -B tools/verify_release.py
python3 -B tools/privacy_check.py
cd benchmark
python3 -B -m unittest discover -s tests -v
```

Mock 測試不替代實機 Host 整合測試。不要上傳私人資料、API Key、Token、憑證、本機 Session 記錄或敏感設定。

## 授權

採用 [MIT 授權](LICENSE)，Copyright (c) 2027 owo0324-owo。本版仍為實驗性發行。
