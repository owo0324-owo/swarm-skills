"""swarm-it 的可執行 Session lifecycle 模組。"""

from .host import BionicToolAdapter, HostAdapter, HostCapabilities, HostSession, ModelInfo, PermissionInspection
from .manager import SessionManager
from .workspace import GitWorktreeAllocator

__all__ = [
    "BionicToolAdapter",
    "HostAdapter",
    "GitWorktreeAllocator",
    "HostCapabilities",
    "HostSession",
    "ModelInfo",
    "PermissionInspection",
    "SessionManager",
]
