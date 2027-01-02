"""Git Worktree 工作區隔離。"""
from __future__ import annotations

from pathlib import Path
import re
import subprocess
import uuid

from .identity import WorkspaceRecord, validate_task_id


class WorkspaceIsolationError(RuntimeError):
    """無法建立可稽核的獨立工作區。"""


class GitWorktreeAllocator:
    def __init__(self, repository: Path):
        self.repository = Path(repository).resolve()
        completed = subprocess.run(
            ["git", "-C", str(self.repository), "rev-parse", "--show-toplevel"],
            capture_output=True,
            text=True,
            check=False,
        )
        if completed.returncode != 0:
            raise WorkspaceIsolationError("指定路徑不是 Git Repository。")

    def create(self, task_id: str) -> WorkspaceRecord:
        validate_task_id(task_id)
        workspace_id = str(uuid.uuid4())
        safe_task = re.sub(r"[^A-Za-z0-9_.-]", "-", task_id)
        branch = f"bionic/task-{safe_task}-{workspace_id[:8]}"
        path = self.repository / ".worktrees" / f"{safe_task}-{workspace_id[:8]}"
        completed = subprocess.run(
            ["git", "-C", str(self.repository), "worktree", "add", "-b", branch, str(path)],
            capture_output=True,
            text=True,
            check=False,
        )
        if completed.returncode != 0:
            detail = completed.stderr.strip() or completed.stdout.strip()
            raise WorkspaceIsolationError(f"Git Worktree 建立失敗：{detail}")
        return WorkspaceRecord(
            workspace_id=workspace_id,
            task_id=task_id,
            repository=str(self.repository),
            path=str(path),
            worktree=True,
            branch=branch,
        )
