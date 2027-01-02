"""Task Identity 與 Session Identity 的生命週期管理。"""
from __future__ import annotations

from dataclasses import asdict
from pathlib import Path
from typing import Callable
import uuid

from .host import (
    CapabilityState,
    CapabilityUnavailable,
    HostAdapter,
    HostError,
    HostSession,
    ModelInfo,
    is_archived_status,
    is_not_archived_status,
    is_unknown_status,
    PermissionDenied,
)
from .identity import (
    PermissionGrant,
    SessionRecord,
    TaskRecord,
    WorkerRecord,
    WorkspaceRecord,
    contract_digest,
    utc_now,
    validate_task_id,
)
from .state import StateStore


class SessionManagerError(RuntimeError):
    """Session lifecycle 的契約錯誤。"""


class PreflightError(SessionManagerError):
    """模型預檢缺少精確且可用的證據。"""


class TaskContractConflict(SessionManagerError):
    """同一 Task ID 被用於不同交付契約。"""


class SessionCreationError(SessionManagerError):
    """Session Creation 失敗或回應不確定，禁止自動重試。"""


class DuplicateDispatchError(SessionManagerError):
    """重複派遣同一執行中任務。"""


class StaleSessionError(SessionManagerError):
    """Session 已封存、失蹤或身分不明，禁止自動重用。"""


class ResultVerificationError(SessionManagerError):
    """結果尚未通過獨立驗收。"""


class WorkspaceIsolationError(SessionManagerError):
    """寫入任務缺少獨立工作區。"""


class DispatchError(SessionManagerError):
    """派遣結果不確定，保留狀態並禁止自動重試。"""


_RESTRICTED_OPERATIONS = {"write", "shell", "network", "delete", "git_commit", "git_push"}
_WORKSPACE_REQUIRED_OPERATIONS = {"write", "shell", "delete", "git_commit", "git_push"}
_KNOWN_OPERATIONS = {"read_only", *_RESTRICTED_OPERATIONS}
_ACTIVE_STATES = {"created", "permission_verified", "permission_unknown", "permission_denied", "dispatching", "running", "completed", "result_verified", "create_unknown", "dispatch_unknown"}
_PERMISSION_STATES = {"created", "permission_verified", "permission_unknown", "permission_denied"}


class SessionManager:
    def __init__(
        self,
        host: HostAdapter,
        state_path: Path,
        max_workers: int = 2,
        default_model_id: str | None = None,
        allow_cloud: bool = False,
    ):
        if max_workers < 1:
            raise ValueError("max_workers 必須大於零。")
        self.host = host
        self.store = StateStore(Path(state_path))
        self.max_workers = max_workers
        self.default_model_id = default_model_id
        self.allow_cloud = allow_cloud

    def identify_task(
        self,
        task_id: str | None = None,
        contract: str = "",
        project_id: str = "self",
        repository: str = "",
    ) -> TaskRecord:
        task_id = task_id or str(uuid.uuid4())
        validate_task_id(task_id)
        if repository:
            repository = str(Path(repository).resolve())
        digest = contract_digest(contract)
        with self.store.transaction() as data:
            existing = data["tasks"].get(task_id)
            if existing is not None:
                if (
                    existing["contract_hash"] != digest
                    or existing.get("repository", "") != repository
                    or existing["project_id"] != project_id
                ):
                    raise TaskContractConflict("同一 Task ID 不得跨契約、Repository 或 Project 重用。")
                return TaskRecord.from_dict(existing)
            task = TaskRecord.create(task_id, contract, project_id, repository)
            data["tasks"][task_id] = asdict(task)
            return task

    def preflight_model(self, model_id: str | None = None, task_id: str | None = None, allow_cloud: bool = False) -> ModelInfo:
        if self.host.capabilities.model_listing is CapabilityState.UNSUPPORTED:
            raise PreflightError("Host 不支援模型清單，無法取得精確 Model ID。")
        try:
            models = self.host.list_models()
        except HostError as error:
            raise PreflightError(f"模型預檢失敗，不進入重試循環：{error}") from error
        requested = model_id or self.default_model_id
        if requested is not None:
            matches = [model for model in models if model.model_id == requested]
            if len(matches) != 1:
                raise PreflightError("指定的 Model ID 不在 Host 實際清單中。")
            selected = matches[0]
        else:
            candidates = [
                model for model in models
                if model.local and "NemoChonk-Nano-95B-A7B" in model.model_id
            ]
            if len(candidates) != 1:
                raise PreflightError("Host 清單沒有唯一的本地 NemoChonk Nano 95B-A7B 模型，請明確指定 Model ID。")
            selected = candidates[0]
        if not selected.available:
            raise PreflightError("模型在 Host 清單中不可用。")
        if not selected.local and not (allow_cloud or self.allow_cloud):
            raise PreflightError("未經明確授權不得自動使用雲端模型。")
        if task_id is not None:
            with self.store.transaction() as data:
                task = data["tasks"].get(task_id)
                if task is None:
                    raise SessionManagerError("Task 尚未識別。")
                task["model_id"] = selected.model_id
                if task.get("state") in {"identified", "queued", "model_preflight"}:
                    task["state"] = "model_preflight"
                task["updated_at"] = utc_now()
                data["tasks"][task_id] = task
        return selected

    def _task(self, task_id: str) -> TaskRecord:
        data = self.store.snapshot()
        record = data["tasks"].get(task_id)
        if record is None:
            raise SessionManagerError(f"找不到 Task {task_id}。")
        return TaskRecord.from_dict(record)

    @staticmethod
    def _validate_identity(data: dict, task: dict, session: dict) -> None:
        if (
            session.get("task_id") != task.get("task_id")
            or task.get("session_id") != session.get("session_id")
            or task.get("worker_id") != session.get("worker_id")
            or task.get("workspace_id") != session.get("workspace_id")
        ):
            raise StaleSessionError("Task、Session、Worker 或 Workspace 身分不一致，禁止重用。")
        worker = data["workers"].get(session.get("worker_id"))
        if (
            worker is None
            or worker.get("task_id") != task.get("task_id")
            or worker.get("session_id") != session.get("session_id")
            or worker.get("workspace_id") != session.get("workspace_id")
        ):
            raise StaleSessionError("Worker 身分綁定缺失或不一致，禁止重用。")
        workspace = data["workspaces"].get(session.get("workspace_id"))
        if workspace is None or workspace.get("task_id") != task.get("task_id"):
            raise StaleSessionError("Workspace 身分綁定缺失或不一致，禁止重用。")
        if task.get("host_project_id") and task["host_project_id"] != session.get("project_id"):
            raise StaleSessionError("Task 與 Session 的 Host Project ID 不一致，禁止重用。")

    @staticmethod
    def _validate_host_identity(host_session: HostSession, project_id: str, session_id: str) -> None:
        if host_session.project_id != project_id or host_session.session_id != session_id:
            raise HostError("Host 回傳的 Session 身分與請求不一致。")

    def _session(self, task_id: str) -> SessionRecord | None:
        data = self.store.snapshot()
        task = data["tasks"].get(task_id)
        if task is None or task.get("session_id") is None:
            return None
        record = data["sessions"].get(task["session_id"])
        if record is None:
            return None
        self._validate_identity(data, task, record)
        return SessionRecord.from_dict(record)

    def get_task(self, task_id: str) -> TaskRecord:
        return self._task(task_id)

    def get_session(self, task_id: str) -> SessionRecord | None:
        return self._session(task_id)

    def get_workspace(self, task_id: str) -> WorkspaceRecord | None:
        task = self._task(task_id)
        if task.workspace_id is None:
            return None
        record = self.store.snapshot()["workspaces"].get(task.workspace_id)
        if record is None:
            return None
        workspace = WorkspaceRecord.from_dict(record)
        if workspace.task_id != task_id or workspace.workspace_id != task.workspace_id:
            raise WorkspaceIsolationError("Task 與 Workspace 身分不一致。")
        return workspace

    def list_tasks(self) -> list[TaskRecord]:
        return [TaskRecord.from_dict(record) for record in self.store.snapshot()["tasks"].values()]

    def list_sessions(self) -> list[SessionRecord]:
        return [SessionRecord.from_dict(record) for record in self.store.snapshot()["sessions"].values()]

    def _capacity(self) -> int:
        if self.host.capabilities.concurrent_execution is not CapabilityState.SUPPORTED:
            return 1
        return self.max_workers

    def _active_count(self, data: dict) -> int:
        sessions = sum(
            1 for record in data["sessions"].values()
            if not record.get("archived", False) and record.get("state") not in {"archived", "cancelled"}
        )
        return sessions + len(data["reservations"])

    @staticmethod
    def _host_archived(session: HostSession) -> bool:
        if is_not_archived_status(session.status):
            return False
        return session.archived or is_archived_status(session.status)

    @staticmethod
    def _host_status_allows_reuse(status: str) -> bool:
        normalized = status.strip().lower()
        return normalized in {"idle", "completed"} or normalized.startswith("running")

    @staticmethod
    def _host_status_allows_dispatch(status: str) -> bool:
        return status.strip().lower() in {"idle", "completed"}

    @staticmethod
    def _validate_operation(operation: str) -> None:
        if operation not in _KNOWN_OPERATIONS:
            raise PermissionDenied(f"未知 operation：{operation}，必須 fail-closed。")

    @staticmethod
    def _check_operation_permission(record: dict, operation: str) -> None:
        SessionManager._validate_operation(operation)
        grant = (record.get("permission_grants") or {}).get(operation)
        allowed = None
        evidence = ""
        if grant is not None:
            expected = {
                "operation": operation,
                "project_id": record["project_id"],
                "session_id": record["session_id"],
                "workspace_id": record["workspace_id"],
            }
            if any(grant.get(key) != value for key, value in expected.items()):
                raise PermissionDenied("權限授予與 Session 身分或操作不符。")
            allowed = grant.get("allowed")
            evidence = grant.get("evidence", "")
        if allowed is False:
            raise PermissionDenied("Host 已明確拒絕此操作。")
        if operation in _RESTRICTED_OPERATIONS and (allowed is not True or not evidence.strip()):
            raise PermissionDenied("受限操作缺少該操作的 Host 權限證據。")

    def _invalidate_permission_grants(self, task_id: str, session_id: str) -> None:
        with self.store.transaction() as data:
            record = data["sessions"][session_id]
            if record.get("state") in {"archived", "archiving", "dispatching", "running", "verifying", "cancelling"}:
                return
            record["permission_grants"] = {}
            record["state"] = "permission_unknown"
            record["updated_at"] = utc_now()
            task = data["tasks"][task_id]
            task["state"] = "permission_unknown"
            task["updated_at"] = utc_now()
            data["sessions"][session_id] = record
            data["tasks"][task_id] = task

    def _mark_session_archived(self, data: dict, session_id: str) -> None:
        session = data["sessions"].get(session_id)
        if session is None:
            return
        session["archived"] = True
        session["state"] = "archived"
        session["host_status"] = "Archived"
        session["updated_at"] = utc_now()
        worker = data["workers"].get(session["worker_id"])
        if worker is not None:
            worker["state"] = "archived"
        task = data["tasks"].get(session["task_id"])
        if task is not None:
            task["state"] = "archived"
            task["updated_at"] = utc_now()

    def allocate_session(
        self,
        task_id: str,
        initialization_prompt: str | None = None,
        workspace: WorkspaceRecord | None = None,
        write_scope: bool = False,
    ) -> TaskRecord:
        """先保留容量並建立 Session，再由 verify_permissions 查證權限。"""
        task = self._task(task_id)
        if task.state == "archived":
            raise StaleSessionError("已封存任務不得自動分配新 Session。")
        if task.state in {"create_unknown", "dispatch_unknown", "failed"}:
            raise StaleSessionError("Session 或派遣結果不明，必須人工對帳，禁止再次分配。")
        if workspace is None and task.workspace_id:
            workspace_record = self.store.snapshot()["workspaces"].get(task.workspace_id)
            if workspace_record is None:
                raise WorkspaceIsolationError("Task 原始 Workspace 紀錄缺失，禁止遺失隔離工作區。")
            workspace = WorkspaceRecord.from_dict(workspace_record)
        effective_write_scope = write_scope or task.write_scope
        if effective_write_scope and (
            workspace is None or not workspace.worktree or not Path(workspace.path).is_dir()
        ):
            raise WorkspaceIsolationError("同一 Repository 的寫入任務必須提供存在的 Git Worktree 或其他獨立工作區。")
        if workspace is not None and workspace.task_id != task_id:
            raise WorkspaceIsolationError("Workspace 必須綁定相同 Task ID。")
        if workspace is not None and task.repository and workspace.repository != task.repository:
            raise WorkspaceIsolationError("Workspace Repository 必須與 Task Repository 一致。")
        model = self.preflight_model(task_id=task_id)
        with self.store.transaction() as data:
            task = data["tasks"][task_id]
            if task.get("state") in {"create_unknown", "dispatch_unknown", "failed"}:
                raise StaleSessionError("Session 或派遣結果不明，禁止再次分配。")
            if task_id in data["reservations"]:
                if task.get("state") == "creating":
                    return TaskRecord.from_dict(task)
                raise StaleSessionError("Session 建立 reservation 尚未對帳，禁止再次分配。")
            if task.get("state") == "creating":
                raise StaleSessionError("Session 建立狀態不一致，禁止再次分配。")
            if workspace is not None:
                existing_workspace_id = task.get("workspace_id")
                if existing_workspace_id and existing_workspace_id != workspace.workspace_id:
                    raise WorkspaceIsolationError("Task 已綁定不同 Workspace，禁止覆蓋原隔離工作區。")
                task["workspace_id"] = workspace.workspace_id
                data["workspaces"][workspace.workspace_id] = asdict(workspace)
            task["write_scope"] = effective_write_scope
            session_id = task.get("session_id")
            if session_id:
                session = data["sessions"].get(session_id)
                if session is not None and not session.get("archived", False):
                    self._validate_identity(data, task, session)
                    if self.host.capabilities.session_status_inspection is CapabilityState.SUPPORTED:
                        try:
                            host_session = self.host.inspect_session(session["project_id"], session_id)
                        except HostError as error:
                            raise StaleSessionError(f"無法確認 Session 是否仍有效：{error}") from error
                        if self._host_archived(host_session):
                            self._mark_session_archived(data, session_id)
                            raise StaleSessionError("Host 已封存 Session，禁止自動重用。")
                        if not self._host_status_allows_reuse(host_session.status):
                            raise StaleSessionError("Host 狀態 unknown 或無法辨識，禁止重用 Session。")
                    else:
                        raise StaleSessionError("Host 狀態查詢 unavailable，禁止自動重用 Session。")
                    return TaskRecord.from_dict(task)
                self._mark_session_archived(data, session_id)
                raise StaleSessionError("本地 Session 已封存，禁止自動重用。")
            if self._active_count(data) >= self._capacity():
                task["state"] = "queued"
                task["updated_at"] = utc_now()
                data["tasks"][task_id] = task
                return TaskRecord.from_dict(task)
            worker_id = str(uuid.uuid4())
            workspace_id = workspace.workspace_id if workspace is not None else task.get("workspace_id") or str(uuid.uuid4())
            reservation = {
                "task_id": task_id,
                "worker_id": worker_id,
                "workspace_id": workspace_id,
                "model_id": model.model_id,
                "project_id": task["project_id"],
            }
            data["reservations"][task_id] = reservation
            task["state"] = "creating"
            task["worker_id"] = worker_id
            task["workspace_id"] = workspace_id
            task["updated_at"] = utc_now()
            data["tasks"][task_id] = task
            if workspace is not None:
                data["workspaces"][workspace_id] = asdict(workspace)
            elif workspace_id not in data["workspaces"]:
                data["workspaces"][workspace_id] = asdict(WorkspaceRecord(
                    workspace_id=workspace_id,
                    task_id=task_id,
                    repository=task.get("repository", ""),
                    path="",
                    worktree=False,
                ))
        try:
            # 分配階段不送出 prompt，避免權限查證前已執行任務。
            host_session = self.host.create_session(
                project_id=task["project_id"],
                title=f"swarm-it-{task_id}",
                prompt=None,
                model_id=model.model_id,
            )
        except Exception as error:
            with self.store.transaction() as data:
                task = data["tasks"][task_id]
                task["state"] = "create_unknown"
                task["updated_at"] = utc_now()
                data["tasks"][task_id] = task
            raise SessionCreationError(f"Session Creation 結果不明，保留 reservation 並禁止自動重試：{error}") from error
        try:
            with self.store.transaction() as data:
                data["reservations"].pop(task_id, None)
                if host_session.session_id in data["sessions"]:
                    raise SessionManagerError("Host 回傳重複 Session ID，身分綁定失敗。")
                session = SessionRecord.create(
                    session_id=host_session.session_id,
                    task_id=task_id,
                    worker_id=task["worker_id"],
                    workspace_id=task["workspace_id"],
                    project_id=host_session.project_id,
                    model_id=model.model_id,
                )
                session.host_status = host_session.status
                data["sessions"][session.session_id] = asdict(session)
                data["workers"][session.worker_id] = asdict(WorkerRecord(
                    worker_id=session.worker_id,
                    session_id=session.session_id,
                    task_id=task_id,
                    workspace_id=session.workspace_id,
                    state="allocated",
                ))
                task = data["tasks"][task_id]
                task["session_id"] = session.session_id
                task["host_project_id"] = host_session.project_id
                task["state"] = "created"
                task["updated_at"] = utc_now()
                data["tasks"][task_id] = task
                return TaskRecord.from_dict(task)
        except Exception as error:
            with self.store.transaction() as data:
                task = data["tasks"][task_id]
                task["state"] = "create_unknown"
                task["updated_at"] = utc_now()
                data["tasks"][task_id] = task
            raise SessionCreationError(f"Session 身分綁定失敗，不自動重試：{error}") from error

    def verify_permissions(self, task_id: str, operation: str) -> SessionRecord:
        session = self._session(task_id)
        if session is None or session.archived:
            raise StaleSessionError("Session 不存在或已封存。")
        if session.state not in _PERMISSION_STATES:
            raise StaleSessionError("Session 執行中、驗收中或狀態不明，禁止重新查證權限。")
        self._validate_operation(operation)
        with self.store.transaction() as data:
            record = data["sessions"][session.session_id]
            task = data["tasks"][task_id]
            self._validate_identity(data, task, record)
            if record.get("state") not in _PERMISSION_STATES:
                raise StaleSessionError("權限查證前 Session狀態已改變。")
            grants = dict(record.get("permission_grants") or {})
            grants.pop(operation, None)
            record["permission_grants"] = grants
            record["state"] = "permission_unknown"
            record["updated_at"] = utc_now()
            task["state"] = "permission_unknown"
            task["updated_at"] = utc_now()
            data["sessions"][session.session_id] = record
            data["tasks"][task_id] = task
        inspection = None
        if self.host.capabilities.permission_inspection is CapabilityState.SUPPORTED:
            try:
                inspection = self.host.inspect_permissions(session.project_id, session.session_id, operation)
            except CapabilityUnavailable:
                self._invalidate_permission_grants(task_id, session.session_id)
                inspection = None
            except HostError as error:
                self._invalidate_permission_grants(task_id, session.session_id)
                raise PermissionDenied(f"權限查證失敗，受限操作保持 fail-closed：{error}") from error
        else:
            self._invalidate_permission_grants(task_id, session.session_id)
        if inspection is None or inspection.allowed is None:
            self._invalidate_permission_grants(task_id, session.session_id)
        if inspection is not None and inspection.operation != operation:
            self._invalidate_permission_grants(task_id, session.session_id)
            inspection = None
            evidence = "Host 回傳的操作與請求不一致，權限保持 unknown。"
            mode = None
            allowed = None
        elif inspection is None:
            evidence = "Host 未提供 Permission Inspection；僅允許非受限操作。"
            mode = None
            allowed = None
        else:
            allowed = inspection.allowed
            mode = inspection.mode
            evidence = inspection.evidence
            if allowed is True and not evidence.strip():
                self._invalidate_permission_grants(task_id, session.session_id)
                allowed = None
                evidence = "Host 未提供可稽核的權限證據。"
        grant = PermissionGrant(
            operation=operation,
            allowed=allowed,
            mode=mode,
            evidence=evidence,
            project_id=session.project_id,
            session_id=session.session_id,
            workspace_id=session.workspace_id,
            verified_at=utc_now(),
        )
        with self.store.transaction() as data:
            record = data["sessions"][session.session_id]
            task = data["tasks"][task_id]
            self._validate_identity(data, task, record)
            if record.get("state") not in {"permission_unknown", "permission_verified", "permission_denied"}:
                raise StaleSessionError("權限查證期間 Session狀態已改變，禁止覆寫執行或封存狀態。")
            record.pop("permission_status", None)
            record.pop("permission_mode", None)
            record.pop("permission_evidence", None)
            grants = dict(record.get("permission_grants", {}))
            grants[operation] = asdict(grant)
            record["permission_grants"] = grants
            next_state = "permission_verified" if allowed is True else "permission_denied" if allowed is False else "permission_unknown"
            record["state"] = next_state
            task["state"] = next_state
            record["updated_at"] = utc_now()
            task["updated_at"] = utc_now()
            data["sessions"][session.session_id] = record
            data["tasks"][task_id] = task
            return SessionRecord.from_dict(record)

    def configure_permissions(self, task_id: str, operation: str, mode: str) -> SessionRecord:
        session = self._session(task_id)
        if session is None or session.state not in _PERMISSION_STATES:
            raise StaleSessionError("Session 不存在或目前狀態禁止配置權限。")
        self._validate_operation(operation)
        with self.store.transaction() as data:
            record = data["sessions"][session.session_id]
            task = data["tasks"][task_id]
            self._validate_identity(data, task, record)
            if record.get("state") not in _PERMISSION_STATES:
                raise StaleSessionError("權限配置前 Session狀態已改變。")
            record["permission_grants"] = {}
            record["state"] = "permission_unknown"
            record["updated_at"] = utc_now()
            task["state"] = "permission_unknown"
            task["updated_at"] = utc_now()
            data["sessions"][session.session_id] = record
            data["tasks"][task_id] = task
        try:
            self.host.configure_permissions(session.project_id, session.session_id, operation, mode)
        except CapabilityUnavailable as error:
            raise CapabilityUnavailable(str(error)) from error
        return self.verify_permissions(task_id, operation)

    def dispatch(self, task_id: str, prompt: str, operation: str = "read_only") -> HostSession:
        session = self._session(task_id)
        if session is None or session.archived:
            raise StaleSessionError("Session 不存在或已封存。")
        task = self._task(task_id)
        if (task.repository or task.write_scope) and operation in _WORKSPACE_REQUIRED_OPERATIONS:
            workspace = self.get_workspace(task_id)
            if workspace is None or not workspace.worktree or not Path(workspace.path).is_dir():
                raise WorkspaceIsolationError("寫入操作必須綁定存在的獨立 Worktree，禁止在原 Repository 直接執行。")
        if self.host.capabilities.task_dispatch is CapabilityState.UNSUPPORTED:
            raise CapabilityUnavailable("Host 不支援 Task Dispatch。")
        if session.state in {"create_unknown", "dispatch_unknown"}:
            raise StaleSessionError("Session 或派遣結果不明，禁止再次派遣。")
        if session.state in {"dispatching", "running"}:
            raise DuplicateDispatchError("同一任務已有執行中派遣，禁止重複送出。")
        if session.state not in _ACTIVE_STATES:
            raise StaleSessionError("Session狀態不明，禁止派遣。")
        self._check_operation_permission(asdict(session), operation)
        if self.host.capabilities.session_status_inspection is not CapabilityState.SUPPORTED:
            raise StaleSessionError("Host 狀態查詢 unavailable，禁止派遣。")
        try:
            host_session = self.host.inspect_session(session.project_id, session.session_id)
            self._validate_host_identity(host_session, session.project_id, session.session_id)
        except HostError as error:
            raise StaleSessionError(f"派遣前無法確認 Session狀態：{error}") from error
        if self._host_archived(host_session):
            with self.store.transaction() as data:
                self._mark_session_archived(data, session.session_id)
            raise StaleSessionError("Session 已封存，禁止派遣。")
        if "running" in host_session.status.lower():
            raise DuplicateDispatchError("Host Session 正在執行，禁止重複派遣。")
        if not self._host_status_allows_dispatch(host_session.status):
            raise StaleSessionError("Host 狀態 unknown 或無法辨識，禁止派遣。")
        with self.store.transaction() as data:
            record = data["sessions"][session.session_id]
            task = data["tasks"][task_id]
            self._validate_identity(data, task, record)
            if record["state"] in {"dispatching", "running"}:
                raise DuplicateDispatchError("派遣競態已被另一個請求佔用。")
            if record["state"] in {"create_unknown", "dispatch_unknown"}:
                raise StaleSessionError("派遣競態發現不明狀態，禁止再次派遣。")
            if record["state"] not in _ACTIVE_STATES:
                raise StaleSessionError("派遣競態發現不明狀態，禁止派遣。")
            self._check_operation_permission(record, operation)
            record["state"] = "dispatching"
            record["dispatch_count"] = record.get("dispatch_count", 0) + 1
            dispatch_count = record["dispatch_count"]
            record["updated_at"] = utc_now()
            task["state"] = "dispatching"
            task["dispatch_count"] = task.get("dispatch_count", 0) + 1
            task["updated_at"] = utc_now()
            data["sessions"][session.session_id] = record
            data["tasks"][task_id] = task
        try:
            host_session = self.host.send_prompt(session.project_id, session.session_id, prompt)
            self._validate_host_identity(host_session, session.project_id, session.session_id)
        except Exception as error:
            with self.store.transaction() as data:
                record = data["sessions"][session.session_id]
                if record.get("state") == "dispatching" and record.get("dispatch_count") == dispatch_count:
                    record["state"] = "dispatch_unknown"
                    record["updated_at"] = utc_now()
                    task = data["tasks"][task_id]
                    task["state"] = "dispatch_unknown"
                    task["updated_at"] = utc_now()
                    data["sessions"][session.session_id] = record
                    data["tasks"][task_id] = task
            raise DispatchError(f"派遣結果不確定，不自動重試：{error}") from error
        status = host_session.status.strip().lower()
        archived = self._host_archived(host_session)
        unknown = is_unknown_status(host_session.status) or not (
            status in {"idle", "completed"} or status.startswith("running")
        )
        if archived or unknown:
            with self.store.transaction() as data:
                record = data["sessions"][session.session_id]
                if record.get("state") == "dispatching" and record.get("dispatch_count") == dispatch_count:
                    if archived:
                        self._mark_session_archived(data, session.session_id)
                    else:
                        record["state"] = "dispatch_unknown"
                        record["updated_at"] = utc_now()
                        task = data["tasks"][task_id]
                        task["state"] = "dispatch_unknown"
                        task["updated_at"] = utc_now()
                        data["sessions"][session.session_id] = record
                        data["tasks"][task_id] = task
            if archived:
                raise StaleSessionError("派遣後 Host 已封存 Session，禁止視為執行中。")
            raise DispatchError("派遣回應 unknown 或無法辨識，保留 dispatch_unknown，禁止重送。")
        with self.store.transaction() as data:
            record = data["sessions"][session.session_id]
            task = data["tasks"][task_id]
            if record.get("state") != "dispatching" or record.get("dispatch_count") != dispatch_count:
                raise DispatchError("派遣狀態已改變，禁止覆寫其他生命週期狀態。")
            self._validate_identity(data, task, record)
            next_state = "running" if status.startswith("running") else "completed"
            record["state"] = next_state
            record["host_status"] = host_session.status
            record["updated_at"] = utc_now()
            task["state"] = next_state
            task["updated_at"] = utc_now()
            data["sessions"][session.session_id] = record
            data["tasks"][task_id] = task
            return host_session

    def wait(self, task_id: str, timeout_seconds: int = 30) -> HostSession:
        session = self._session(task_id)
        if session is None or session.archived:
            raise StaleSessionError("Session 不存在或已封存。")
        if session.state in {"create_unknown", "dispatch_unknown", "dispatching", "verifying", "archiving", "cancelling"}:
            raise StaleSessionError("派遣或生命週期操作尚未確認，禁止自動等待或轉為可派遣狀態。")
        try:
            host_session = self.host.wait_for_session(session.project_id, session.session_id, timeout_seconds)
            self._validate_host_identity(host_session, session.project_id, session.session_id)
        except HostError as error:
            raise StaleSessionError(f"等待 Session 失敗或身分不明：{error}") from error
        status = host_session.status.strip().lower()
        archived = self._host_archived(host_session)
        unknown = is_unknown_status(host_session.status) or not (
            status in {"idle", "completed"} or status.startswith("running")
        )
        with self.store.transaction() as data:
            record = data["sessions"][session.session_id]
            task = data["tasks"][task_id]
            self._validate_identity(data, task, record)
            if not archived and record.get("state") not in {"running", "completed"}:
                raise StaleSessionError("等待時生命週期狀態已改變，禁止覆寫其他操作。")
            record["host_status"] = host_session.status
            if archived:
                self._mark_session_archived(data, session.session_id)
            elif unknown:
                record["state"] = "dispatch_unknown"
                task["state"] = "dispatch_unknown"
                task["updated_at"] = utc_now()
                data["tasks"][task_id] = task
            elif status.startswith("running"):
                record["state"] = "running"
                task["state"] = "running"
                task["updated_at"] = utc_now()
                data["tasks"][task_id] = task
            else:
                record["state"] = "completed"
                task["state"] = "completed"
                task["updated_at"] = utc_now()
                data["tasks"][task_id] = task
            record["updated_at"] = utc_now()
            data["sessions"][session.session_id] = record
        if archived:
            raise StaleSessionError("Host 已封存 Session，等待結果不能視為完成。")
        if unknown:
            raise StaleSessionError("等待結果 unknown 或無法辨識，禁止視為完成或重送。")
        return host_session

    def verify_result(self, task_id: str, verifier: Callable[[HostSession], bool]) -> SessionRecord:
        session = self._session(task_id)
        if session is None or session.dispatch_count < 1:
            raise ResultVerificationError("尚未派遣任務，不能宣稱結果已驗收。")
        if session.state in {"create_unknown", "dispatch_unknown"}:
            raise StaleSessionError("派遣結果不明，禁止自動驗收或封存。")
        if session.state not in {"running", "completed", "result_verified"}:
            raise ResultVerificationError("派遣尚未確認或其他生命週期操作進行中，不能驗收。")
        dispatch_count = session.dispatch_count
        with self.store.transaction() as data:
            record = data["sessions"][session.session_id]
            task = data["tasks"][task_id]
            self._validate_identity(data, task, record)
            if record.get("state") not in {"running", "completed", "result_verified"}:
                raise ResultVerificationError("驗收前生命週期狀態已改變。")
            record["state"] = "verifying"
            task["state"] = "verifying"
            record["updated_at"] = utc_now()
            task["updated_at"] = utc_now()
            data["sessions"][session.session_id] = record
            data["tasks"][task_id] = task
        try:
            host_session = self.host.inspect_session(session.project_id, session.session_id)
            self._validate_host_identity(host_session, session.project_id, session.session_id)
        except Exception as error:
            with self.store.transaction() as data:
                record = data["sessions"][session.session_id]
                if record.get("state") == "verifying":
                    record["state"] = "dispatch_unknown"
                    task = data["tasks"][task_id]
                    task["state"] = "dispatch_unknown"
                    record["updated_at"] = utc_now()
                    task["updated_at"] = utc_now()
                    data["sessions"][session.session_id] = record
                    data["tasks"][task_id] = task
            raise ResultVerificationError(f"無法確認 Host 結果或 Session 身分：{error}") from error
        if self._host_archived(host_session):
            with self.store.transaction() as data:
                record = data["sessions"][session.session_id]
                if record.get("state") == "verifying":
                    self._mark_session_archived(data, session.session_id)
            raise StaleSessionError("Host 已封存 Session，不能驗收或封存。")
        status = host_session.status.strip().lower()
        if status not in {"idle", "completed"}:
            recovery_state = "running" if status.startswith("running") else "dispatch_unknown"
            with self.store.transaction() as data:
                record = data["sessions"][session.session_id]
                if record.get("state") == "verifying":
                    record["state"] = recovery_state
                    task = data["tasks"][task_id]
                    task["state"] = recovery_state
                    record["host_status"] = host_session.status
                    record["updated_at"] = utc_now()
                    task["updated_at"] = utc_now()
                    data["sessions"][session.session_id] = record
                    data["tasks"][task_id] = task
            raise ResultVerificationError("Host Session 尚未完成或狀態不明。")
        try:
            accepted = verifier(host_session)
        except Exception as error:
            with self.store.transaction() as data:
                record = data["sessions"][session.session_id]
                if record.get("state") == "verifying":
                    record["state"] = "completed"
                    task = data["tasks"][task_id]
                    task["state"] = "completed"
                    record["updated_at"] = utc_now()
                    task["updated_at"] = utc_now()
                    data["sessions"][session.session_id] = record
                    data["tasks"][task_id] = task
            raise ResultVerificationError(f"獨立驗收器執行失敗：{error}") from error
        if not accepted:
            with self.store.transaction() as data:
                record = data["sessions"][session.session_id]
                if record.get("state") == "verifying":
                    record["state"] = "completed"
                    task = data["tasks"][task_id]
                    task["state"] = "completed"
                    record["updated_at"] = utc_now()
                    task["updated_at"] = utc_now()
                    data["sessions"][session.session_id] = record
                    data["tasks"][task_id] = task
            raise ResultVerificationError("獨立驗收器拒絕結果。")
        with self.store.transaction() as data:
            record = data["sessions"][session.session_id]
            task = data["tasks"][task_id]
            if record.get("state") != "verifying" or record.get("dispatch_count") != dispatch_count:
                raise ResultVerificationError("驗收期間派遣狀態已改變，不能宣稱結果已通過。")
            self._validate_identity(data, task, record)
            record["state"] = "result_verified"
            record["host_status"] = host_session.status
            record["updated_at"] = utc_now()
            task["state"] = "result_verified"
            task["updated_at"] = utc_now()
            data["sessions"][session.session_id] = record
            data["tasks"][task_id] = task
            return SessionRecord.from_dict(record)

    def archive(self, task_id: str) -> SessionRecord:
        session = self._session(task_id)
        if session is None or session.state != "result_verified":
            raise ResultVerificationError("只有結果驗收後才能封存 Session。")
        with self.store.transaction() as data:
            record = data["sessions"][session.session_id]
            task = data["tasks"][task_id]
            self._validate_identity(data, task, record)
            if record.get("state") != "result_verified":
                raise ResultVerificationError("封存前結果驗收狀態已改變。")
            record["state"] = "archiving"
            task["state"] = "archiving"
            record["updated_at"] = utc_now()
            task["updated_at"] = utc_now()
            data["sessions"][session.session_id] = record
            data["tasks"][task_id] = task
        try:
            host_session = self.host.archive_session(session.project_id, session.session_id)
            self._validate_host_identity(host_session, session.project_id, session.session_id)
        except Exception as error:
            with self.store.transaction() as data:
                record = data["sessions"][session.session_id]
                if record.get("state") == "archiving":
                    record["state"] = "result_verified"
                    task = data["tasks"][task_id]
                    task["state"] = "result_verified"
                    record["updated_at"] = utc_now()
                    task["updated_at"] = utc_now()
                    data["sessions"][session.session_id] = record
                    data["tasks"][task_id] = task
            raise SessionManagerError(f"Host 封存失敗或身分不明，本地狀態恢復為 result_verified：{error}") from error
        if not self._host_archived(host_session):
            with self.store.transaction() as data:
                record = data["sessions"][session.session_id]
                if record.get("state") == "archiving":
                    record["state"] = "result_verified"
                    task = data["tasks"][task_id]
                    task["state"] = "result_verified"
                    record["updated_at"] = utc_now()
                    task["updated_at"] = utc_now()
                    data["sessions"][session.session_id] = record
                    data["tasks"][task_id] = task
            raise SessionManagerError("Host 未回傳 Archived，本地狀態維持 result_verified。")
        with self.store.transaction() as data:
            record = data["sessions"][session.session_id]
            if record.get("state") != "archiving":
                raise SessionManagerError("封存期間狀態已改變，禁止覆寫其他生命週期狀態。")
            self._mark_session_archived(data, session.session_id)
            record = data["sessions"][session.session_id]
            record["host_status"] = "Archived"
            data["sessions"][session.session_id] = record
            return SessionRecord.from_dict(record)

    def cancel(self, task_id: str) -> SessionRecord:
        session = self._session(task_id)
        if session is None or session.archived or session.state in {
            "archived", "archiving", "cancelling", "verifying", "dispatching", "create_unknown", "dispatch_unknown"
        }:
            raise StaleSessionError("Session 不存在、已封存或目前狀態禁止取消。")
        with self.store.transaction() as data:
            record = data["sessions"][session.session_id]
            task = data["tasks"][task_id]
            self._validate_identity(data, task, record)
            if record.get("state") in {"archived", "archiving", "cancelling", "verifying", "dispatching"}:
                raise StaleSessionError("取消前 Session狀態已改變。")
            record["state"] = "cancelling"
            task["state"] = "cancelling"
            record["updated_at"] = utc_now()
            task["updated_at"] = utc_now()
            data["sessions"][session.session_id] = record
            data["tasks"][task_id] = task
        try:
            host_session = self.host.cancel_session(session.project_id, session.session_id)
            self._validate_host_identity(host_session, session.project_id, session.session_id)
        except Exception as error:
            with self.store.transaction() as data:
                record = data["sessions"][session.session_id]
                if record.get("state") == "cancelling":
                    record["state"] = "dispatch_unknown"
                    task = data["tasks"][task_id]
                    task["state"] = "dispatch_unknown"
                    record["updated_at"] = utc_now()
                    task["updated_at"] = utc_now()
                    data["sessions"][session.session_id] = record
                    data["tasks"][task_id] = task
            raise SessionManagerError(f"取消結果不明，保留 dispatch_unknown：{error}") from error
        if self._host_archived(host_session):
            with self.store.transaction() as data:
                record = data["sessions"][session.session_id]
                if record.get("state") == "cancelling":
                    self._mark_session_archived(data, session.session_id)
            raise StaleSessionError("Host 已封存 Session，不能取消為一般執行狀態。")
        if host_session.status.strip().lower() not in {"cancelled", "idle", "completed"}:
            with self.store.transaction() as data:
                record = data["sessions"][session.session_id]
                if record.get("state") == "cancelling":
                    record["state"] = "dispatch_unknown"
                    task = data["tasks"][task_id]
                    task["state"] = "dispatch_unknown"
                    record["updated_at"] = utc_now()
                    task["updated_at"] = utc_now()
                    data["sessions"][session.session_id] = record
                    data["tasks"][task_id] = task
            raise SessionManagerError("Host 未確認取消，保留 dispatch_unknown，禁止自動重試。")
        with self.store.transaction() as data:
            record = data["sessions"][session.session_id]
            task = data["tasks"][task_id]
            if record.get("state") != "cancelling":
                raise SessionManagerError("取消期間狀態已改變，禁止覆寫其他生命週期狀態。")
            self._validate_identity(data, task, record)
            record["state"] = "cancelled"
            record["host_status"] = host_session.status
            record["updated_at"] = utc_now()
            task["state"] = "cancelled"
            task["updated_at"] = utc_now()
            data["sessions"][session.session_id] = record
            data["tasks"][task_id] = task
            return SessionRecord.from_dict(record)

    def allocate_queued(self, initialization_prompt: str | None = None) -> list[TaskRecord]:
        queued = [task for task in self.list_tasks() if task.state == "queued"]
        return [
            self.allocate_session(task.task_id, initialization_prompt, write_scope=task.write_scope)
            for task in queued
        ]
