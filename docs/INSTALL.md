# Install and use / 安裝及使用

## Bionic 實驗版 v0.3.4

先讀 [安全警告](../SAFETY.md)。不要因選用 Skill 就授權修改生產或私人資料；先使用隔離測試專案，並獨立審查實際行為。

1. 備份現有 `swarm-explore`、`swarm-it` 及其啟用設定。
2. 從 Repository 的 `skills/` 匯入兩個完整 Skill 資料夾。`swarm-it/scripts/` 必須一併保留，否則只能使用文字工作流程，不能執行 Runtime。
3. 使用 Bionic 實際註冊／匯入介面，確認名稱、檔案雜湊與啟用狀態；不要覆蓋無關設定或修改全域模型。
4. 開啟新對話，依 [swarm-it](../skills/swarm-it/SKILL.md) 的九步生命週期派遣。唯讀探索不需要工作 Session。

## Runtime Host bridge

Runtime 命令列需要一個已驗證的 Host bridge，並設定：

```sh
export SWARM_BIONIC_TOOL_COMMAND='已驗證的 bridge 命令'
PYTHONPATH=skills/swarm-it/scripts python3 -m swarm_runtime.cli capabilities --project self
```

目前本機 shell 沒有可直接呼叫的 `bionic_tool` 命令，因此不假設 CLI 可直接連線 Host。bridge 必須只轉呼叫已授權的原生工具，不能讀取私人設定、繞過審查或偽造權限證據。

CLI `verify` 必須提供獨立 `verifier-command`；command 必須在交付結果通過時才回傳 0。可選的 `result-file` 與 `expected-sha256` 只做 artefact 完整性檢查，Idle 不單獨構成語意驗收。

寫入任務可使用獨立 Worktree：

```sh
PYTHONPATH=skills/swarm-it/scripts python3 -m swarm_runtime.cli allocate \
  --task-id task-write --contract '隔離寫入' --repository /path/to/repo --write-scope
PYTHONPATH=skills/swarm-it/scripts python3 -m swarm_runtime.cli allocate-queued
```

`allocate` 不會在建立階段送出 prompt；若明確提供 `--initialization-prompt`，會在建立並完成 read_only 權限查證後才派遣。`cancel` 也會確認 Host 回應，封存 Session 不得被取消復活。

## 權限與模型

- 模型預檢從 Host 實際清單取得精確 Model ID，並以 `models.get_info` 確認可用性；預設只選唯一的本地 NemoChonk Nano 95B-A7B，使用者可明確指定其他可用模型，CLI `--model` 代表明確授權。
- 未經授權不得自動切換付費雲端模型。
- 若 Host 提供原生權限設定／查詢，只有在使用者授權且能力驗證後才使用；否則 Session 建立與非受限工作可繼續，受限操作 fail-closed。
- 人工授權時，使用者必須在正確 Project 的 Host UI 選擇模式與模型，並提供可稽核的原生回讀證據；Runtime 不代為修改全域設定。

## 測試與 rollback

```sh
python3 -B -m unittest tests/test_swarm_runtime.py -v
python3 -B tools/verify_release.py
python3 -B tools/privacy_check.py
```

Rollback（回復）時，先停止或取消相關 Worker，再透過 Bionic 原有註冊介面恢復備份的 Skill；不要刪除模型權重、專案資料庫或無關設定。正式版本回復方法見最終發行報告。
