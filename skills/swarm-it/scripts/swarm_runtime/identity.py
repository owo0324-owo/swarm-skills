"""任務、Session、Worker 與工作區的身分契約。"""
from __future__ import annotations

from dataclasses import dataclass, field, fields
from datetime import datetime, timezone
from pathlib import Path
import hashlib
import re


_TASK_ID_PATTERN = re.compile(r"^[A-Za-z0-9][A-Za-z0-9_.:-]{0,127}$")


def utc_now() -> str:
    return datetime.now(timezone.utc).isoformat()


def contract_digest(contract: str) -> str:
    return hashlib.sha256(contract.encode("utf-8")).hexdigest()


def validate_task_id(task_id: str) -> str:
    if not _TASK_ID_PATTERN.fullmatch(task_id):
        raise ValueError("Task ID 必須是非空的安全字串，長度不超過 128。")
    return task_id


@dataclass
class TaskRecord:
    task_id: str
    contract_hash: str
    project_id: str
    host_project_id: str | None = None
    repository: str = ""
    state: str = "identified"
    session_id: str | None = None
    worker_id: str | None = None
    workspace_id: str | None = None
    model_id: str | None = None
    write_scope: bool = False
    dispatch_count: int = 0
    created_at: str = ""
    updated_at: str = ""

    def __post_init__(self):
        if self.repository:
            self.repository = str(Path(self.repository).resolve())

    @classmethod
    def create(cls, task_id: str, contract: str, project_id: str, repository: str = "") -> "TaskRecord":
        validate_task_id(task_id)
        if not project_id:
            raise ValueError("Project ID 不能為空。")
        timestamp = utc_now()
        return cls(
            task_id=task_id,
            contract_hash=contract_digest(contract),
            project_id=project_id,
            repository=repository,
            created_at=timestamp,
            updated_at=timestamp,
        )

    @classmethod
    def from_dict(cls, data: dict) -> "TaskRecord":
        names = {item.name for item in fields(cls)}
        return cls(**{key: value for key, value in data.items() if key in names})


@dataclass
class SessionRecord:
    session_id: str
    task_id: str
    worker_id: str
    workspace_id: str
    project_id: str
    model_id: str
    state: str = "created"
    archived: bool = False
    dispatch_count: int = 0
    permission_grants: dict[str, dict] = field(default_factory=dict)
    permission_generations: dict[str, int] = field(default_factory=dict)
    host_status: str = "unknown"
    created_at: str = ""
    updated_at: str = ""

    @classmethod
    def create(
        cls,
        session_id: str,
        task_id: str,
        worker_id: str,
        workspace_id: str,
        project_id: str,
        model_id: str,
    ) -> "SessionRecord":
        if not session_id or not worker_id or not workspace_id:
            raise ValueError("Session、Worker 與 Workspace ID 不得為空。")
        timestamp = utc_now()
        return cls(
            session_id=session_id,
            task_id=task_id,
            worker_id=worker_id,
            workspace_id=workspace_id,
            project_id=project_id,
            model_id=model_id,
            created_at=timestamp,
            updated_at=timestamp,
        )

    @classmethod
    def from_dict(cls, data: dict) -> "SessionRecord":
        names = {item.name for item in fields(cls)}
        return cls(**{key: value for key, value in data.items() if key in names})


@dataclass
class PermissionGrant:
    operation: str
    allowed: bool | None
    mode: str | None
    evidence: str
    project_id: str
    session_id: str
    workspace_id: str
    verified_at: str
    generation: int = 0

    @classmethod
    def from_dict(cls, data: dict) -> "PermissionGrant":
        return cls(**data)


@dataclass
class WorkerRecord:
    worker_id: str
    session_id: str
    task_id: str
    workspace_id: str
    state: str = "allocated"

    @classmethod
    def from_dict(cls, data: dict) -> "WorkerRecord":
        return cls(**data)


@dataclass
class WorkspaceRecord:
    workspace_id: str
    task_id: str
    repository: str
    path: str
    worktree: bool = False
    branch: str | None = None

    def __post_init__(self):
        if self.repository:
            self.repository = str(Path(self.repository).resolve())

    @classmethod
    def from_dict(cls, data: dict) -> "WorkspaceRecord":
        return cls(**data)
