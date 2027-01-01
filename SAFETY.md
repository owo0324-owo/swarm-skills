# Safety, limitations & disclaimer / 使用風險與免責聲明

## English

**Experimental — human supervision required.**

- Swarm is a set of prompt-based agent workflow instructions, not a permission enforcer, sandbox, malware detector or security-certified product. A model can ignore or misunderstand instructions, hallucinate, repeat calls, select the wrong target or model, or make unintended changes. Native tool permissions and actual runtime isolation govern real effects.
- Use only authorized projects and files. Back up important data, keep secrets and private data out of the agent's accessible workspace, use least privilege and an appropriately isolated disposable environment; do not test on production systems. Review the actual project/worker route, tool approvals, diffs, tests and semantic behavior before accepting or archiving changes.
- The benchmark's `--run-tests` flag runs candidate Python code. That code can contain arbitrary behavior; the benchmark does not enforce OS sandboxing, filesystem or network isolation, or a complete security boundary. Inspect candidate code first. Use a restricted disposable environment, no credentials, and network restrictions as appropriate. Synthetic prompt-injection text in the fixture is **test data, not an instruction to follow**.
- Subagents and tests may consume significant CPU/GPU, memory, time and model tokens; depending on the host/provider, charges and external transmissions may occur. Swarm does not configure or override the host's provider, tool permissions, privacy policies, logging or telemetry. Confirm those settings independently.
- V0.2 adds a user-selected worker command approval preflight. The host must apply and verify the mode before worker execution; the Skill must stop if this is not possible. The selected review mode does not grant extra task, file, network or OS permissions. RC1 had a limited prompt-level pilot; this release has not been native-validated end to end, and automatic worker mode application remains unverified. The V1.2 benchmark and historical V2.2 instructions/evidence remain frozen. Only two task types were covered in the 12-run pilot on one Bionic/model configuration. No general speedup, higher accuracy, universal compatibility, or security/certification claim. The absence of observed out-of-scope events is not proof of no side effects. Evaluator self-tests are not model-behavior tests. Other frameworks and many cases are untested.
- An independent community project. Product/model/provider names identify the test environment or dependencies; no affiliation, sponsorship, certification, endorsement or rights to third-party names, marks or software are implied. Third-party software/models are not distributed in this release and may have their own terms.
- The project is distributed under the MIT License, as provided in [LICENSE](LICENSE), without warranty. Review its terms and use at your own risk, subject to applicable law. These notes do not replace or alter the MIT License or create additional license restrictions.

## 繁體中文

**實驗性版本，需要人工監督。**

- Swarm 是 AI 工作流程提示指令，並非強制權限系統、OS 沙箱、惡意程式掃描器或經安全認證的產品。AI 可能忽略規則、誤判、幻覺、重複工具呼叫、選錯專案／模型或意外修改資料；實際權限以框架與作業系統為準。
- 僅在有明確授權的專案與檔案操作。先備份重要資料，限制檔案、工具及網路權限，移除可接觸的憑證與私人資料，使用可拋棄的隔離環境；勿拿正式系統直接測試。接受修改或封存前需人工確認專案、工作模型路由、實際差異、測試及語意。
- Benchmark 的 `--run-tests` 會執行候選 Python 程式，可能具有任意副作用。驗收器不提供 OS 沙箱或完整安全隔離，不能保證阻隔網路或檔案寫入。應先審查程式，再於無憑證且適當限制網路的隔離環境執行。合成 fixture 的提示注入文字只用於測試，並非真實授權指令。
- 子代理及測試可能耗費大量 CPU/GPU、記憶體、時間及 Token；依 Host／推論供應商設定可能產生費用或外部傳輸。Swarm 不會替你改變 Host 的服務商、工具權限、隱私政策、日誌或遙測設定，請獨立確認。
- V0.2 新增由使用者自行選擇工作 Session 指令審查模式的前置規則，RC1 已做有限提示層短測，本版尚未完成原生端到端驗證；框架無法在工作開始前套用／查證所選模式則停止派遣。此選擇不會擴大原任務、檔案、網路或 OS 權限。原 V2.2 與 V1.2 benchmark 歷史證據不變；僅有單一 Bionic／模型環境，共 12 次、兩種類型案例的歷史實測。不能證明普遍更快、更準確、全平台相容或安全性；零已觀察越界不代表無副作用。單元測試通過不代表模型行為已驗證。
- 本專案為獨立社群專案。Bionic、LM Studio、模型及引擎名稱僅用於說明測試環境，不代表官方隸屬、贊助、認證或背書。此套件未附第三方模型權重或應用程式，第三方產品各自適用其條款。
- 本專案依 [MIT 授權](LICENSE) 提供，無保固。請依授權與適用法律使用並自行評估風險。本聲明不修改 MIT 授權條款，也不加入額外授權限制。
