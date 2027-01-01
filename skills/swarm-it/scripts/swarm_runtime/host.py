"""Host 能力偵測與 Bionic 原生工具 Adapter（Host Adapter，Host 介面轉接器）。

能力狀態使用 supported、unsupported、unknown 三種狀態；unknown 不代表可用，
也不代表必須阻擋 Session 建立。權限證據必須來自 Host，Adapter 不會自行編造。
"""
from __future__ import annotations

from dataclasses import dataclass, replace
from enum import Enum
import re
import shlex
import subprocess
from typing import Callable, Protocol, Sequence


class CapabilityState(str, Enum):
    SUPPORTED = "supported"
    UNSUPPORTED = "unsupported"
    UNKNOWN = "unknown"


@dataclass(frozen=True)
class HostCapabilities:
    session_creation: CapabilityState = CapabilityState.UNKNOWN
    model_selection: CapabilityState = CapabilityState.UNKNOWN
    permission_configuration: CapabilityState = CapabilityState.UNKNOWN
    permission_inspection: CapabilityState = CapabilityState.UNKNOWN
    task_dispatch: CapabilityState = CapabilityState.UNKNOWN
    session_status_inspection: CapabilityState = CapabilityState.UNKNOWN
    session_cancellation: CapabilityState = CapabilityState.UNKNOWN
    session_archive: CapabilityState = CapabilityState.UNKNOWN
    concurrent_execution: CapabilityState = CapabilityState.UNKNOWN
    model_listing: CapabilityState = CapabilityState.UNKNOWN

    def is_supported(self, name: str) -> bool:
        return getattr(self, name) is CapabilityState.SUPPORTED


def bionic_capabilities() -> HostCapabilities:
    """依已查證的 Bionic 原生介面設定；權限與並行能力保持 unknown。"""
    return HostCapabilities(
        session_creation=CapabilityState.SUPPORTED,
        model_selection=CapabilityState.SUPPORTED,
        permission_configuration=CapabilityState.UNKNOWN,
        permission_inspection=CapabilityState.UNKNOWN,
        task_dispatch=CapabilityState.SUPPORTED,
        session_status_inspection=CapabilityState.SUPPORTED,
        session_cancellation=CapabilityState.SUPPORTED,
        session_archive=CapabilityState.SUPPORTED,
        concurrent_execution=CapabilityState.UNKNOWN,
        model_listing=CapabilityState.SUPPORTED,
    )


@dataclass(frozen=True)
class ModelInfo:
    model_id: str
    name: str
    local: bool
    available: bool = True


@dataclass
class HostSession:
    project_id: str
    session_id: str
    title: str
    status: str = "unknown"
    model_id: str | None = None
    archived: bool = False
    permission_status: str = "unknown"
    permission_mode: str | None = None


def is_archived_status(status: str) -> bool:
    normalized = status.strip().lower()
    return normalized == "archived" or normalized.startswith("archived ") or normalized.startswith("[archived]")


def is_not_archived_status(status: str) -> bool:
    normalized = status.strip().lower()
    return normalized == "not archived" or normalized.startswith("not archived ")


def is_unknown_status(status: str) -> bool:
    normalized = status.strip().lower()
    return not normalized or normalized in {"unknown", "unavailable", "not available", "not_available"}


def has_archived_confirmation(output: str) -> bool:
    for line in output.splitlines():
        normalized = line.strip()
        if is_not_archived_status(normalized):
            continue
        if is_archived_status(normalized):
            return True
    return False


@dataclass(frozen=True)
class PermissionInspection:
    operation: str
    allowed: bool | None
    mode: str | None = None
    evidence: str = ""


class HostAdapter(Protocol):
    """Session Manager 可依賴的 Host 介面。"""

    capabilities: HostCapabilities

    def list_models(self) -> list[ModelInfo]: ...
    def create_session(self, project_id: str, title: str, prompt: str, model_id: str | None = None) -> HostSession: ...
    def inspect_session(self, project_id: str, session_id: str) -> HostSession: ...
    def inspect_permissions(self, project_id: str, session_id: str, operation: str) -> PermissionInspection: ...
    def configure_permissions(self, project_id: str, session_id: str, operation: str, mode: str) -> None: ...
    def send_prompt(self, project_id: str, session_id: str, prompt: str) -> HostSession: ...
    def wait_for_session(self, project_id: str, session_id: str, timeout_seconds: int = 30) -> HostSession: ...
    def cancel_session(self, project_id: str, session_id: str) -> HostSession: ...
    def archive_session(self, project_id: str, session_id: str) -> HostSession: ...
    def set_session_model(self, project_id: str, session_id: str, model_id: str) -> HostSession: ...


class HostError(RuntimeError):
    """Host 呼叫失敗或回應無法稽核。"""


class HostTimeoutError(HostError):
    """Host 呼叫逾時，Session 或派遣結果不明。"""


class CapabilityUnavailable(HostError):
    """Host 不支援或尚未證實某項能力。"""


class PermissionDenied(HostError):
    """受限操作缺少有效權限證據。"""


class ToolCaller(Protocol):
    def __call__(self, name: str, args: list[str]) -> str:
        """以原生工具名稱與參數陣列呼叫 Host。"""


class CommandToolCaller:
    """透過使用者指定的 Host bridge（Host 橋接程式）執行原生工具，不內建任何權限繞道。"""

    def __init__(self, command: str | Sequence[str], timeout_seconds: int = 120):
        self.command = shlex.split(command) if isinstance(command, str) else list(command)
        self.timeout_seconds = timeout_seconds
        if not self.command:
            raise ValueError("Host bridge command 不能為空。")

    def __call__(self, name: str, args: list[str]) -> str:
        try:
            completed = subprocess.run(
                [*self.command, name, *args],
                capture_output=True,
                text=True,
                timeout=self.timeout_seconds,
                check=False,
            )
        except subprocess.TimeoutExpired as error:
            raise HostTimeoutError(f"Host bridge timeout: {name}") from error
        if completed.returncode != 0:
            detail = completed.stderr.strip() or completed.stdout.strip()
            raise HostError(f"Host bridge failed ({completed.returncode}): {detail}")
        return completed.stdout


PermissionConfigurer = Callable[[str, str, str, str], None]
PermissionInspector = Callable[[str, str, str], PermissionInspection]


class BionicToolAdapter:
    """將已驗證的 Bionic 原生工具介面轉成 HostAdapter。

    caller 必須由 Host 整合層提供；本專案不假設 shell 上存在 bionic_tool 命令。
    permission_configurer 與 permission_inspector 只有在 Host 明確提供時才設定。
    """

    def __init__(
        self,
        caller: ToolCaller,
        capabilities: HostCapabilities | None = None,
        permission_configurer: PermissionConfigurer | None = None,
        permission_inspector: PermissionInspector | None = None,
    ):
        self.caller = caller
        self.capabilities = capabilities or bionic_capabilities()
        self.permission_configurer = permission_configurer
        self.permission_inspector = permission_inspector

    def detect_capabilities(self, project_id: str | None = None) -> HostCapabilities:
        """只執行唯讀探測，未成功的有副作用能力維持 unknown。"""
        detected = replace(self.capabilities)
        try:
            self.list_models()
            detected = replace(detected, model_listing=CapabilityState.SUPPORTED)
        except CapabilityUnavailable:
            detected = replace(detected, model_listing=CapabilityState.UNSUPPORTED)
        except HostError:
            detected = replace(detected, model_listing=CapabilityState.UNKNOWN)
        if project_id is not None:
            try:
                self.caller("introspection.list_sessions", ["--project", project_id, "--limit", "1", "--page", "1"])
                detected = replace(detected, session_status_inspection=CapabilityState.SUPPORTED)
            except HostError:
                detected = replace(detected, session_status_inspection=CapabilityState.UNKNOWN)
        return detected

    def list_models(self) -> list[ModelInfo]:
        try:
            output = self.caller("models.list", ["--limit", "100", "--page", "1"])
        except HostError as error:
            raise CapabilityUnavailable(f"模型清單不可用：{error}") from error
        models: list[ModelInfo] = []
        lines = output.splitlines()
        for index, line in enumerate(lines):
            model_id = line.strip()
            if not re.match(r"^(local|cloud):", model_id):
                continue
            name = lines[index + 1].removeprefix("Name: ").strip() if index + 1 < len(lines) else model_id
            models.append(ModelInfo(model_id=model_id, name=name, local=model_id.startswith("local:"), available=True))
        return models

    def create_session(self, project_id: str, title: str, prompt: str, model_id: str | None = None) -> HostSession:
        if self.capabilities.session_creation is CapabilityState.UNSUPPORTED:
            raise CapabilityUnavailable("Host 不支援 Session Creation。")
        args = ["--project", project_id, "--title", title, "--prompt", prompt]
        if model_id is not None:
            if self.capabilities.model_selection is CapabilityState.UNSUPPORTED:
                raise CapabilityUnavailable("Host 不支援 Model Selection。")
            args.extend(["--model", model_id])
        output = self.caller("session_control.create_session", args)
        match = re.search(r"Created session\s+(\S+)/(\S+)", output)
        if not match:
            raise HostError(f"Session Creation 回應無法解析，不自動重試：{output}")
        return HostSession(project_id=match.group(1), session_id=match.group(2), title=title, model_id=model_id)

    def inspect_session(self, project_id: str, session_id: str) -> HostSession:
        if self.capabilities.session_status_inspection is CapabilityState.UNSUPPORTED:
            raise CapabilityUnavailable("Host 不支援 Session Status Inspection。")
        output = self.caller(
            "introspection.read_session",
            ["--project", project_id, "--session", session_id, "--type", "tool", "--limit", "1"],
        )
        status_match = re.search(r"^Status:\s*(.+)$", output, re.MULTILINE)
        model_match = re.search(r"^Model:\s*(.+)$", output, re.MULTILINE)
        status = status_match.group(1).strip() if status_match else "unknown"
        return HostSession(
            project_id=project_id,
            session_id=session_id,
            title="",
            status=status,
            model_id=model_match.group(1).strip() if model_match else None,
            archived=is_archived_status(status) or "[Archived]" in output,
        )

    def configure_permissions(self, project_id: str, session_id: str, operation: str, mode: str) -> None:
        if self.capabilities.permission_configuration is not CapabilityState.SUPPORTED or self.permission_configurer is None:
            raise CapabilityUnavailable("Host 未提供可稽核的 Permission Configuration 介面。")
        self.permission_configurer(project_id, session_id, operation, mode)

    def inspect_permissions(self, project_id: str, session_id: str, operation: str) -> PermissionInspection:
        if self.capabilities.permission_inspection is not CapabilityState.SUPPORTED or self.permission_inspector is None:
            raise CapabilityUnavailable("Host 未提供可稽核的 Permission Inspection 介面。")
        return self.permission_inspector(project_id, session_id, operation)

    def send_prompt(self, project_id: str, session_id: str, prompt: str) -> HostSession:
        if self.capabilities.task_dispatch is CapabilityState.UNSUPPORTED:
            raise CapabilityUnavailable("Host 不支援 Task Dispatch。")
        self.caller("session_control.send_prompt", ["--project", project_id, "--session", session_id, "--prompt", prompt])
        return self.inspect_session(project_id, session_id)

    def wait_for_session(self, project_id: str, session_id: str, timeout_seconds: int = 30) -> HostSession:
        self.caller(
            "introspection.wait_for_session",
            ["--project", project_id, "--session", session_id, "--timeout-seconds", str(timeout_seconds)],
        )
        return self.inspect_session(project_id, session_id)

    def cancel_session(self, project_id: str, session_id: str) -> HostSession:
        if self.capabilities.session_cancellation is not CapabilityState.SUPPORTED:
            raise CapabilityUnavailable("Host 不支援 Session Cancellation。")
        self.caller("session_control.interrupt_session", ["--project", project_id, "--session", session_id])
        return self.inspect_session(project_id, session_id)

    def archive_session(self, project_id: str, session_id: str) -> HostSession:
        if self.capabilities.session_archive is not CapabilityState.SUPPORTED:
            raise CapabilityUnavailable("Host 不支援 Session Archive。")
        output = self.caller("session_control.set_session_archived", ["--project", project_id, "--session", session_id, "--archived", "true"])
        inspected = None
        try:
            inspected = self.inspect_session(project_id, session_id)
        except HostError:
            if not has_archived_confirmation(output):
                raise
        inspected_not_archived = inspected is not None and is_not_archived_status(inspected.status)
        confirmed = not inspected_not_archived and (
            has_archived_confirmation(output)
            or (
                inspected is not None
                and (inspected.archived or is_archived_status(inspected.status))
            )
        )
        if not confirmed:
            raise HostError("Host 未回傳 Archived，禁止更新本地封存狀態。")
        return HostSession(
            project_id=project_id,
            session_id=session_id,
            title="",
            status="Archived",
            archived=True,
        )

    def set_session_model(self, project_id: str, session_id: str, model_id: str) -> HostSession:
        if self.capabilities.model_selection is not CapabilityState.SUPPORTED:
            raise CapabilityUnavailable("Host 不支援 Model Selection。")
        self.caller("session_control.set_session_model", ["--project", project_id, "--session", session_id, "--model", model_id])
        return self.inspect_session(project_id, session_id)
