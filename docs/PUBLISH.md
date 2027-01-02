# Publication checklist / 發布前確認清單

正式 Repository：`https://github.com/owo0324-owo/swarm-skills`。建議版本：`v0.3.4-experimental`。

1. 確認 Repository、Remote URL、Branch、Tag、Release 與工作區狀態；保留無關的使用者修改。
2. 備份目前正式版本，建立獨立修正 Branch；不要建立新 Repository、改寫歷史或 Force Push。
3. 完成程式修改與離線測試，再更新 SKILL.md、README、CHANGELOG、VERSION、release-manifest 與技術文件。
4. 依實際變更程度更新 Semantic Version；本次為權限 generation 競態修正與 CLI 契約補強，使用 `0.3.4-experimental`。
5. 建立清楚說明的 Commit，Push 至現有 Repository，建立 Pull Request。
6. 執行 Code Review、GitHub Actions CI 與既有 Regression Test；修正所有阻擋合併的問題。
7. 依 Repository 保護規則合併；建立對應 Version Tag 與 GitHub Release。
8. 更新正式安裝版本，執行安裝後 Smoke Test，並核對本地版本、Tag 與 Release 的 Commit。
9. 若部署失敗，恢復上一個可正常使用的版本；保留本地修改並清楚回報阻擋原因。

公開前必須審查所有 staged files、Git history 與隱私檢查。不要上傳私人資料、API Key、Token、憑證、本機 Session 記錄、原始 transcript 或敏感設定。Runtime 状態檔只保存身分 metadata，且必須排除於 Repository。

Mock Test 不得直接標為實機整合 PASS；T03、T04 的實機權限部分與 Session Cancellation 測試必須在 Release 說明中保留，T18 只標為限定 Smoke 範圍的 PASS。
