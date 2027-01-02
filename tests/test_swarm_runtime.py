#!/usr/bin/env python3
"""以隔離 Fake Host（模擬 Host）執行 Session lifecycle 回歸測試。"""
from __future__ import annotations

import hashlib
import io
import json
import shlex
import sys
import tempfile
import threading
import unittest
from contextlib import redirect_stderr, redirect_stdout
from unittest.mock import patch
from dataclasses import replace
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "skills" / "swarm-it" / "scripts"))

from swarm_runtime.host import (
    BionicToolAdapter,
    CapabilityState,
    HostCapabilities,
    HostError,
    HostSession,
    ModelInfo,
    PermissionInspection,
    bionic_capabilities,
)
from swarm_runtime.manager import (
    DispatchError,
    DuplicateDispatchError,
    PermissionDenied,
    PreflightError,
    ResultVerificationError,
    SessionCreationError,
    SessionManager,
    SessionManagerError,
    StaleSessionError,
    WorkspaceIsolationError,
    TaskContractConflict,
)
from swarm_runtime.cli import main as cli_main
from swarm_runtime.cli import run_result_verifier, verify_delivery_artifact
from swarm_runtime.workspace import GitWorktreeAllocator

MODEL_ID = "local:example/NemoChonk-Nano-95B-A7B-IQ3_XXS.gguf"


class FakeHost:
    def __init__(self, permission_inspection: CapabilityState = CapabilityState.SUPPORTED):
        self.capabilities = HostCapabilities(
            session_creation=CapabilityState.SUPPORTED,
            model_selection=CapabilityState.SUPPORTED,
            permission_configuration=CapabilityState.UNSUPPORTED,
            permission_inspection=permission_inspection,
            task_dispatch=CapabilityState.SUPPORTED,
            session_status_inspection=CapabilityState.SUPPORTED,
            session_cancellation=CapabilityState.SUPPORTED,
            session_archive=CapabilityState.SUPPORTED,
            concurrent_execution=CapabilityState.SUPPORTED,
            model_listing=CapabilityState.SUPPORTED,
        )
        self.models = [ModelInfo(model_id=MODEL_ID, name="NemoChonk", local=True, available=True)]
        self.sessions: dict[str, HostSession] = {}
        self.create_calls: list[str] = []
        self.send_calls: list[str] = []
        self.permission_allowed: bool | None = True
        self.lock = threading.Lock()

    def list_models(self) -> list[ModelInfo]:
        return list(self.models)

    def create_session(self, project_id: str, title: str, prompt: str, model_id: str | None = None):
        with self.lock:
            session_id = f"session-{len(self.sessions) + 1}"
            self.create_calls.append(session_id)
            self.sessions[session_id] = HostSession(
                project_id=project_id,
                session_id=session_id,
                title=title,
                status="Idle",
                model_id=model_id,
            )
            return self.sessions[session_id]

    def inspect_session(self, project_id: str, session_id: str) -> HostSession:
        return self.sessions[session_id]

    def inspect_permissions(self, project_id: str, session_id: str, operation: str) -> PermissionInspection:
        return PermissionInspection(
            operation=operation,
            allowed=self.permission_allowed,
            mode="fake-verified" if self.permission_allowed is not None else None,
            evidence="fake-host-inspection",
        )

    def send_prompt(self, project_id: str, session_id: str, prompt: str) -> HostSession:
        with self.lock:
            self.send_calls.append(session_id)
            self.sessions[session_id].status = "Running"
            return self.sessions[session_id]

    def wait_for_session(self, project_id: str, session_id: str, timeout_seconds: int = 30) -> HostSession:
        self.sessions[session_id].status = "Idle"
        return self.sessions[session_id]

    def cancel_session(self, project_id: str, session_id: str) -> HostSession:
        self.sessions[session_id].status = "Cancelled"
        return self.sessions[session_id]

    def archive_session(self, project_id: str, session_id: str) -> HostSession:
        self.sessions[session_id].archived = True
        self.sessions[session_id].status = "Archived"
        return self.sessions[session_id]

    def set_session_model(self, project_id: str, session_id: str, model_id: str) -> HostSession:
        self.sessions[session_id].model_id = model_id
        return self.sessions[session_id]


class SessionLifecycleTests(unittest.TestCase):
    def setUp(self):
        self.tempdir = tempfile.TemporaryDirectory()
        self.host = FakeHost()
        self.manager = SessionManager(
            self.host,
            Path(self.tempdir.name) / "state.json",
            max_workers=2,
            default_model_id=MODEL_ID,
        )

    def tearDown(self):
        self.tempdir.cleanup()

    def identify(self, task_id: str, contract: str = "獨立任務"):
        return self.manager.identify_task(task_id=task_id, contract=contract, project_id="project-test")

    def allocate(self, task_id: str):
        return self.manager.allocate_session(task_id=task_id, initialization_prompt="只建立 Session，不要執行任務。")

    def test_t01_model_preflight_uses_exact_local_model(self):
        self.assertEqual(self.manager.preflight_model().model_id, MODEL_ID)
        self.assertTrue(self.manager.preflight_model().local)

    def test_t02_t03_t09_session_precedes_permission_verification(self):
        self.identify("task-create")
        events = []
        original_create = self.host.create_session
        original_inspect = self.host.inspect_permissions

        def create(*args, **kwargs):
            events.append("create")
            return original_create(*args, **kwargs)

        def inspect(*args, **kwargs):
            events.append("permission")
            return original_inspect(*args, **kwargs)

        self.host.create_session = create
        self.host.inspect_permissions = inspect
        self.allocate("task-create")
        self.manager.verify_permissions("task-create", operation="read_only")
        self.assertEqual(events, ["create", "permission"])
        self.assertEqual(len(self.host.create_calls), 1)

    def test_t04_t08_restricted_operation_fails_closed_without_permission_api(self):
        host = FakeHost(permission_inspection=CapabilityState.UNSUPPORTED)
        manager = SessionManager(host, Path(self.tempdir.name) / "unknown.json", default_model_id=MODEL_ID)
        manager.identify_task(task_id="task-denied", contract="寫入", project_id="project-test")
        manager.allocate_session(task_id="task-denied", initialization_prompt="只建立 Session。")
        manager.verify_permissions("task-denied", operation="write")
        with self.assertRaises(PermissionDenied):
            manager.dispatch(task_id="task-denied", prompt="寫入", operation="write")
        manager.dispatch(task_id="task-denied", prompt="唯讀", operation="read_only")
        self.assertEqual(len(host.send_calls), 1)

    def test_t05_t16_different_tasks_have_distinct_identity_bindings(self):
        self.identify("task-a", "任務 A")
        self.identify("task-b", "任務 B")
        self.allocate("task-a")
        self.allocate("task-b")
        session_a = self.manager.get_session("task-a")
        session_b = self.manager.get_session("task-b")
        self.assertNotEqual(session_a.session_id, session_b.session_id)
        self.assertNotEqual(session_a.worker_id, session_b.worker_id)
        self.assertNotEqual(session_a.workspace_id, session_b.workspace_id)
        self.assertEqual(session_a.task_id, "task-a")
        self.assertEqual(session_b.task_id, "task-b")

    def test_t06_same_task_reuses_only_its_active_session(self):
        self.identify("task-continue", "同一交付契約")
        self.allocate("task-continue")
        first = self.manager.get_session("task-continue")
        self.allocate("task-continue")
        second = self.manager.get_session("task-continue")
        self.assertEqual(first.session_id, second.session_id)
        self.assertEqual(len(self.host.create_calls), 1)

    def test_t07_t14_parallel_capacity_and_queue(self):
        manager = SessionManager(self.host, Path(self.tempdir.name) / "queue.json", max_workers=1, default_model_id=MODEL_ID)
        manager.identify_task(task_id="task-1", contract="一", project_id="project-test")
        manager.identify_task(task_id="task-2", contract="二", project_id="project-test")
        manager.allocate_session(task_id="task-1", initialization_prompt="建立")
        queued = manager.allocate_session(task_id="task-2", initialization_prompt="建立")
        self.assertEqual(queued.state, "queued")
        self.assertEqual(len(self.host.sessions), 1)
        self.assertIsNone(manager.get_session("task-2"))

    def test_t11_duplicate_dispatch_is_rejected(self):
        self.identify("task-dispatch")
        self.allocate("task-dispatch")
        self.manager.verify_permissions("task-dispatch", operation="read_only")
        self.manager.dispatch(task_id="task-dispatch", prompt="第一次", operation="read_only")
        with self.assertRaises(DuplicateDispatchError):
            self.manager.dispatch(task_id="task-dispatch", prompt="重複", operation="read_only")
        self.assertEqual(len(self.host.send_calls), 1)

    def test_t12_t15_archived_session_is_never_reused(self):
        self.identify("task-old")
        self.allocate("task-old")
        self.manager.verify_permissions("task-old", operation="read_only")
        self.manager.dispatch(task_id="task-old", prompt="執行", operation="read_only")
        self.manager.wait("task-old")
        self.manager.verify_result("task-old", verifier=lambda session: True)
        self.manager.archive("task-old")
        self.identify("task-new")
        self.allocate("task-new")
        self.assertNotEqual(
            self.manager.get_session("task-old").session_id,
            self.manager.get_session("task-new").session_id,
        )
        self.assertTrue(self.manager.get_session("task-old").archived)

    def test_t13_concurrent_allocation_has_one_winner(self):
        self.identify("task-race")
        barrier = threading.Barrier(2)
        errors = []

        def allocate():
            try:
                barrier.wait()
                self.allocate("task-race")
            except Exception as error:
                errors.append(error)

        threads = [threading.Thread(target=allocate) for _ in range(2)]
        for thread in threads:
            thread.start()
        for thread in threads:
            thread.join()
        self.assertEqual(errors, [])
        self.assertEqual(len(self.host.create_calls), 1)
        self.assertEqual(len(self.manager.list_sessions()), 1)

    def test_t17_host_capability_fallback_does_not_require_permission_api(self):
        host = FakeHost(permission_inspection=CapabilityState.UNSUPPORTED)
        manager = SessionManager(host, Path(self.tempdir.name) / "fallback.json", default_model_id=MODEL_ID)
        manager.identify_task(task_id="task-fallback", contract="唯讀", project_id="project-test")
        manager.allocate_session(task_id="task-fallback", initialization_prompt="建立")
        manager.verify_permissions("task-fallback", operation="read_only")
        manager.dispatch(task_id="task-fallback", prompt="唯讀", operation="read_only")
        self.assertEqual(len(host.send_calls), 1)

    def test_worktree_identity_is_isolated_per_task(self):
        with tempfile.TemporaryDirectory() as directory:
            repository = Path(directory) / "repo"
            repository.mkdir()
            import subprocess
            subprocess.run(["git", "init", "-q", str(repository)], check=True)
            subprocess.run(["git", "-C", str(repository), "config", "user.email", "fixture@example.invalid"], check=True)
            subprocess.run(["git", "-C", str(repository), "config", "user.name", "Test"], check=True)
            (repository / "README.md").write_text("test\n", encoding="utf-8")
            subprocess.run(["git", "-C", str(repository), "add", "README.md"], check=True)
            subprocess.run(["git", "-C", str(repository), "commit", "-qm", "initial"], check=True)
            allocator = GitWorktreeAllocator(repository)
            first = allocator.create("task-worktree-a")
            second = allocator.create("task-worktree-b")
            self.assertNotEqual(first.path, second.path)
            self.assertNotEqual(first.workspace_id, second.workspace_id)
            self.assertTrue(Path(first.path).is_dir())
            self.assertTrue(Path(second.path).is_dir())

    def test_t07_unknown_concurrency_degrades_to_serial(self):
        self.host.capabilities = replace(self.host.capabilities, concurrent_execution=CapabilityState.UNKNOWN)
        manager = SessionManager(self.host, Path(self.tempdir.name) / "serial.json", max_workers=2, default_model_id=MODEL_ID)
        manager.identify_task(task_id="serial-a", contract="一", project_id="project-test")
        manager.identify_task(task_id="serial-b", contract="二", project_id="project-test")
        manager.allocate_session(task_id="serial-a", initialization_prompt="建立")
        queued = manager.allocate_session(task_id="serial-b", initialization_prompt="建立")
        self.assertEqual(queued.state, "queued")
        self.assertEqual(len(self.host.sessions), 1)

    def test_permission_denied_blocks_even_read_only(self):
        self.host.permission_allowed = False
        self.identify("task-explicit-denied")
        self.allocate("task-explicit-denied")
        self.manager.verify_permissions("task-explicit-denied", operation="read_only")
        with self.assertRaises(PermissionDenied):
            self.manager.dispatch(task_id="task-explicit-denied", prompt="唯讀", operation="read_only")
        self.assertEqual(self.host.send_calls, [])

    def test_dispatch_failure_does_not_retry(self):
        self.identify("task-dispatch-failure")
        self.allocate("task-dispatch-failure")
        self.manager.verify_permissions("task-dispatch-failure", operation="read_only")
        def fail_send(*args, **kwargs):
            self.host.send_calls.append(args[1])
            raise HostError("派遣結果不明")
        self.host.send_prompt = fail_send
        with self.assertRaises(Exception):
            self.manager.dispatch(task_id="task-dispatch-failure", prompt="執行", operation="read_only")
        self.assertEqual(self.manager.get_session("task-dispatch-failure").state, "dispatch_unknown")
        self.assertEqual(len(self.host.send_calls), 1)

    def test_state_survives_manager_restart(self):
        self.identify("task-restart")
        self.allocate("task-restart")
        restarted = SessionManager(self.host, Path(self.tempdir.name) / "state.json", default_model_id=MODEL_ID)
        self.assertEqual(restarted.get_session("task-restart").session_id, self.manager.get_session("task-restart").session_id)
        self.assertEqual(len(self.host.create_calls), 1)

    def test_archive_requires_result_verification(self):
        self.identify("task-not-verified")
        self.allocate("task-not-verified")
        with self.assertRaises(ResultVerificationError):
            self.manager.archive("task-not-verified")
        self.assertFalse(self.manager.get_session("task-not-verified").archived)

    def test_bionic_adapter_parses_native_creation_and_status(self):
        def caller(name, args):
            if name == "session_control.create_session":
                return "Created session project-live/session-live probe."
            if name == "introspection.read_session":
                return "Status: Idle\nModel: local:example/NemoChonk-Nano-95B-A7B-IQ3_XXS.gguf\n"
            raise HostError("unexpected")
        adapter = BionicToolAdapter(caller, capabilities=bionic_capabilities())
        created = adapter.create_session("project-live", "probe", "只建立", MODEL_ID)
        inspected = adapter.inspect_session("project-live", "session-live")
        self.assertEqual(created.session_id, "session-live")
        self.assertEqual(inspected.status, "Idle")
        self.assertEqual(inspected.model_id, MODEL_ID)

    def test_dispatch_unknown_cannot_be_dispatched_or_waited_again(self):
        self.identify("task-unknown-dispatch")
        self.allocate("task-unknown-dispatch")
        self.manager.verify_permissions("task-unknown-dispatch", operation="read_only")
        def fail_send(*args, **kwargs):
            self.host.send_calls.append(args[1])
            raise HostError("派遣結果不明")
        self.host.send_prompt = fail_send
        with self.assertRaises(Exception):
            self.manager.dispatch(task_id="task-unknown-dispatch", prompt="第一次", operation="read_only")
        with self.assertRaises(StaleSessionError):
            self.manager.dispatch(task_id="task-unknown-dispatch", prompt="第二次", operation="read_only")
        with self.assertRaises(StaleSessionError):
            self.manager.wait("task-unknown-dispatch")
        self.assertEqual(len(self.host.send_calls), 1)

    def test_permission_grant_is_bound_to_operation(self):
        self.identify("task-operation-scope")
        self.allocate("task-operation-scope")
        self.manager.verify_permissions("task-operation-scope", operation="read_only")
        for operation in ("write", "git_push"):
            with self.subTest(operation=operation):
                with self.assertRaises(PermissionDenied):
                    self.manager.dispatch(task_id="task-operation-scope", prompt=operation, operation=operation)
        self.assertEqual(self.host.send_calls, [])

    def test_task_id_cannot_be_reused_across_projects(self):
        self.manager.identify_task(task_id="task-cross-project", contract="同一契約", project_id="project-a")
        with self.assertRaises(TaskContractConflict):
            self.manager.identify_task(task_id="task-cross-project", contract="同一契約", project_id="project-b")
        self.assertEqual(len(self.host.create_calls), 0)

    def test_archive_requires_host_archived_confirmation(self):
        self.identify("task-archive-confirmation")
        self.allocate("task-archive-confirmation")
        self.manager.verify_permissions("task-archive-confirmation", operation="read_only")
        self.manager.dispatch(task_id="task-archive-confirmation", prompt="執行", operation="read_only")
        self.manager.wait("task-archive-confirmation")
        self.manager.verify_result("task-archive-confirmation", verifier=lambda session: True)
        self.host.archive_session = lambda project_id, session_id: HostSession(
            project_id=project_id,
            session_id=session_id,
            title="",
            status="Idle",
            archived=False,
        )
        with self.assertRaises(Exception):
            self.manager.archive("task-archive-confirmation")
        self.assertFalse(self.manager.get_session("task-archive-confirmation").archived)
        self.assertEqual(self.manager.get_session("task-archive-confirmation").state, "result_verified")

    def test_session_creation_timeout_cannot_allocate_another_worker(self):
        self.identify("task-create-timeout")
        calls = []
        def timeout_create(*args, **kwargs):
            calls.append(args)
            raise TimeoutError("建立逾時，結果不明")
        self.host.create_session = timeout_create
        with self.assertRaises(SessionCreationError):
            self.allocate("task-create-timeout")
        self.assertEqual(self.manager.get_task("task-create-timeout").state, "create_unknown")
        with self.assertRaises(StaleSessionError):
            self.allocate("task-create-timeout")
        self.assertEqual(len(calls), 1)

    def test_matching_operation_grant_allows_restricted_operation(self):
        self.identify("task-write-grant")
        self.allocate("task-write-grant")
        self.manager.verify_permissions("task-write-grant", operation="write")
        self.manager.dispatch(task_id="task-write-grant", prompt="寫入", operation="write")
        self.assertEqual(len(self.host.send_calls), 1)

    def test_legacy_global_permission_is_not_authorization(self):
        self.identify("task-legacy-permission")
        self.allocate("task-legacy-permission")
        state_path = Path(self.tempdir.name) / "state.json"
        data = json.loads(state_path.read_text(encoding="utf-8"))
        session_id = data["tasks"]["task-legacy-permission"]["session_id"]
        data["sessions"][session_id]["permission_status"] = "verified"
        data["sessions"][session_id]["permission_mode"] = "legacy-global"
        data["sessions"][session_id]["permission_evidence"] = "legacy"
        state_path.write_text(json.dumps(data), encoding="utf-8")
        restarted = SessionManager(self.host, state_path, default_model_id=MODEL_ID)
        with self.assertRaises(PermissionDenied):
            restarted.dispatch(task_id="task-legacy-permission", prompt="寫入", operation="write")
        self.assertEqual(self.host.send_calls, [])

    def test_bionic_archive_requires_archived_confirmation(self):
        def caller(name, args):
            if name == "session_control.set_session_archived":
                return "ok"
            if name == "introspection.read_session":
                return "Status: Idle\n"
            raise HostError("unexpected")
        adapter = BionicToolAdapter(caller, capabilities=bionic_capabilities())
        with self.assertRaises(HostError):
            adapter.archive_session("project-live", "session-live")

    def test_unknown_operation_is_fail_closed(self):
        self.identify("task-unknown-operation")
        self.allocate("task-unknown-operation")
        self.manager.verify_permissions("task-unknown-operation", operation="read_only")
        with self.assertRaises(PermissionDenied):
            self.manager.dispatch(task_id="task-unknown-operation", prompt="未知", operation="unknown_operation")
        self.assertEqual(self.host.send_calls, [])

    def test_unknown_host_status_blocks_session_reuse(self):
        self.identify("task-unknown-reuse")
        self.allocate("task-unknown-reuse")
        session_id = self.manager.get_session("task-unknown-reuse").session_id
        self.host.sessions[session_id].status = "unknown"
        with self.assertRaises(StaleSessionError):
            self.allocate("task-unknown-reuse")
        self.assertEqual(len(self.host.create_calls), 1)

    def test_unknown_host_status_blocks_dispatch(self):
        self.identify("task-unknown-dispatch-status")
        self.allocate("task-unknown-dispatch-status")
        self.manager.verify_permissions("task-unknown-dispatch-status", operation="read_only")
        session_id = self.manager.get_session("task-unknown-dispatch-status").session_id
        self.host.sessions[session_id].status = "unknown"
        with self.assertRaises(StaleSessionError):
            self.manager.dispatch(task_id="task-unknown-dispatch-status", prompt="執行", operation="read_only")
        self.assertEqual(self.host.send_calls, [])

    def test_unknown_wait_result_is_not_completed(self):
        self.identify("task-unknown-wait")
        self.allocate("task-unknown-wait")
        self.manager.verify_permissions("task-unknown-wait", operation="read_only")
        self.manager.dispatch(task_id="task-unknown-wait", prompt="執行", operation="read_only")
        self.host.wait_for_session = lambda project_id, session_id, timeout_seconds: HostSession(
            project_id=project_id,
            session_id=session_id,
            title="",
            status="unknown",
        )
        with self.assertRaises(StaleSessionError):
            self.manager.wait("task-unknown-wait")
        self.assertEqual(self.manager.get_session("task-unknown-wait").state, "dispatch_unknown")
        with self.assertRaises(StaleSessionError):
            self.manager.dispatch(task_id="task-unknown-wait", prompt="重送", operation="read_only")
        self.assertEqual(len(self.host.send_calls), 1)

    def test_failed_permission_requery_invalidates_old_grant(self):
        self.identify("task-requery-failure")
        self.allocate("task-requery-failure")
        self.manager.verify_permissions("task-requery-failure", operation="write")
        def fail_inspection(*args, **kwargs):
            raise HostError("權限重新查詢失敗")
        self.host.inspect_permissions = fail_inspection
        with self.assertRaises(PermissionDenied):
            self.manager.verify_permissions("task-requery-failure", operation="write")
        with self.assertRaises(PermissionDenied):
            self.manager.dispatch(task_id="task-requery-failure", prompt="寫入", operation="write")
        self.assertEqual(self.host.send_calls, [])

    def test_permission_generation_rejects_stale_allow_after_newer_denial(self):
        self.identify("task-permission-generation")
        self.allocate("task-permission-generation")
        first_started = threading.Event()
        release_first = threading.Event()
        call_lock = threading.Lock()
        call_count = 0

        def inspect_permissions(project_id, session_id, operation):
            nonlocal call_count
            with call_lock:
                call_count += 1
                current_call = call_count
            if current_call == 1:
                first_started.set()
                if not release_first.wait(timeout=5):
                    raise HostError("競態測試逾時")
                return PermissionInspection(
                    operation=operation,
                    allowed=True,
                    mode="old-allow",
                    evidence="舊允許結果",
                )
            release_first.set()
            return PermissionInspection(
                operation=operation,
                allowed=False,
                mode="new-deny",
                evidence="新拒絕結果",
            )

        self.host.inspect_permissions = inspect_permissions

        def verify():
            try:
                self.manager.verify_permissions("task-permission-generation", operation="write")
            except Exception:
                # 舊結果被拒絕時，最終狀態仍必須保留最新拒絕。
                pass

        first = threading.Thread(target=verify)
        second = threading.Thread(target=verify)
        first.start()
        self.assertTrue(first_started.wait(timeout=5))
        second.start()
        second.join(timeout=5)
        self.assertFalse(second.is_alive())
        release_first.set()
        first.join(timeout=5)
        self.assertFalse(first.is_alive())
        session = self.manager.get_session("task-permission-generation")
        self.assertEqual(session.state, "permission_denied")
        self.assertEqual(session.permission_generations["write"], 2)
        self.assertEqual(session.permission_grants["write"]["generation"], 2)
        self.assertFalse(session.permission_grants["write"]["allowed"])
        with self.assertRaises(PermissionDenied):
            self.manager.dispatch("task-permission-generation", "寫入", "write")
        self.assertEqual(self.host.send_calls, [])

    def test_not_archived_is_not_confirmed_archived(self):
        self.identify("task-not-archived")
        self.allocate("task-not-archived")
        self.manager.verify_permissions("task-not-archived", operation="read_only")
        self.manager.dispatch(task_id="task-not-archived", prompt="執行", operation="read_only")
        self.manager.wait("task-not-archived")
        self.manager.verify_result("task-not-archived", verifier=lambda session: True)
        self.host.archive_session = lambda project_id, session_id: HostSession(
            project_id=project_id,
            session_id=session_id,
            title="",
            status="Not archived",
            archived=False,
        )
        with self.assertRaises(SessionManagerError):
            self.manager.archive("task-not-archived")
        self.assertFalse(self.manager.get_session("task-not-archived").archived)

    def test_queued_task_keeps_original_worktree(self):
        with tempfile.TemporaryDirectory() as directory:
            repository = Path(directory) / "repo"
            repository.mkdir()
            import subprocess
            subprocess.run(["git", "init", "-q", str(repository)], check=True)
            subprocess.run(["git", "-C", str(repository), "config", "user.email", "fixture@example.invalid"], check=True)
            subprocess.run(["git", "-C", str(repository), "config", "user.name", "Test"], check=True)
            (repository / "README.md").write_text("test\n", encoding="utf-8")
            subprocess.run(["git", "-C", str(repository), "add", "README.md"], check=True)
            subprocess.run(["git", "-C", str(repository), "commit", "-qm", "initial"], check=True)
            allocator = GitWorktreeAllocator(repository)
            manager = SessionManager(self.host, Path(self.tempdir.name) / "queued-worktree.json", max_workers=1, default_model_id=MODEL_ID)
            manager.identify_task(task_id="task-occupy", contract="佔用", project_id="project-test", repository=str(repository))
            manager.identify_task(task_id="task-queued", contract="排隊", project_id="project-test", repository=str(repository))
            manager.allocate_session(task_id="task-occupy", initialization_prompt="建立")
            worktree = allocator.create("task-queued")
            queued = manager.allocate_session(task_id="task-queued", initialization_prompt="建立", workspace=worktree, write_scope=True)
            self.assertEqual(queued.state, "queued")
            self.assertEqual(queued.workspace_id, worktree.workspace_id)
            manager.verify_permissions("task-occupy", operation="read_only")
            manager.dispatch(task_id="task-occupy", prompt="執行", operation="read_only")
            manager.wait("task-occupy")
            manager.verify_result("task-occupy", verifier=lambda session: True)
            manager.archive("task-occupy")
            manager.allocate_queued("建立")
            allocated = manager.get_session("task-queued")
            self.assertEqual(allocated.workspace_id, worktree.workspace_id)
            self.assertEqual(allocated.workspace_id, queued.workspace_id)

    def test_cli_verify_checks_delivery_artifact_hash(self):
        with tempfile.TemporaryDirectory() as directory:
            result_file = Path(directory) / "result.txt"
            result_file.write_bytes(b"delivered-result")
            expected = hashlib.sha256(result_file.read_bytes()).hexdigest()
            self.assertTrue(verify_delivery_artifact(str(result_file), expected))
            with self.assertRaises(ResultVerificationError):
                verify_delivery_artifact(str(result_file), "0" * 64)

    def test_bionic_not_archived_status_is_not_archived(self):
        def caller(name, args):
            if name == "introspection.read_session":
                return "Status: Not archived\n"
            raise HostError("unexpected")
        adapter = BionicToolAdapter(caller, capabilities=bionic_capabilities())
        self.assertFalse(adapter.inspect_session("project-live", "session-live").archived)

    def test_cli_verifier_command_controls_acceptance(self):
        session = HostSession(project_id="project-test", session_id="session-test", title="", status="Idle")
        success = f"{shlex.quote(sys.executable)} -c 'import sys; sys.exit(0)'"
        failure = f"{shlex.quote(sys.executable)} -c 'import sys; sys.exit(1)'"
        self.assertTrue(run_result_verifier(success, "task-cli", session))
        with self.assertRaises(ResultVerificationError):
            run_result_verifier(failure, "task-cli", session)

    def test_bionic_not_archived_response_is_rejected(self):
        def caller(name, args):
            if name == "session_control.set_session_archived":
                return "Not Archived session-live"
            if name == "introspection.read_session":
                return "Status: Idle\n"
            raise HostError("unexpected")
        adapter = BionicToolAdapter(caller, capabilities=bionic_capabilities())
        with self.assertRaises(HostError):
            adapter.archive_session("project-live", "session-live")

    def test_unknown_status_capability_blocks_reuse_and_dispatch(self):
        self.host.capabilities = replace(
            self.host.capabilities,
            session_status_inspection=CapabilityState.UNKNOWN,
        )
        manager = SessionManager(self.host, Path(self.tempdir.name) / "unknown-status-capability.json", default_model_id=MODEL_ID)
        manager.identify_task(task_id="task-status-capability", contract="狀態", project_id="project-test")
        manager.allocate_session(task_id="task-status-capability", initialization_prompt="建立")
        with self.assertRaises(StaleSessionError):
            manager.allocate_session(task_id="task-status-capability", initialization_prompt="建立")
        manager.verify_permissions("task-status-capability", operation="read_only")
        with self.assertRaises(StaleSessionError):
            manager.dispatch(task_id="task-status-capability", prompt="執行", operation="read_only")
        self.assertEqual(self.host.send_calls, [])

    def test_cli_verify_requires_independent_verifier(self):
        with redirect_stderr(io.StringIO()):
            with self.assertRaises(SystemExit):
                cli_main(["verify", "--task-id", "task-cli"])

    def test_bionic_create_session_omits_prompt_when_not_dispatched(self):
        calls = []
        def caller(name, args):
            calls.append((name, args))
            return "Created session project-live/session-live probe."
        adapter = BionicToolAdapter(caller, capabilities=bionic_capabilities())
        adapter.create_session("project-live", "probe", "", MODEL_ID)
        create_args = next(args for name, args in calls if name == "session_control.create_session")
        self.assertNotIn("--prompt", create_args)

    def test_allocate_creates_session_without_initial_prompt(self):
        self.identify("task-no-initial-prompt")
        prompts = []
        original_create = self.host.create_session
        def create(project_id, title, prompt, model_id=None):
            prompts.append(prompt)
            return original_create(project_id, title, prompt, model_id)
        self.host.create_session = create
        self.allocate("task-no-initial-prompt")
        self.assertEqual(prompts, [None])

    def test_unknown_dispatch_response_is_not_marked_running(self):
        self.identify("task-unknown-dispatch-response")
        self.allocate("task-unknown-dispatch-response")
        self.manager.verify_permissions("task-unknown-dispatch-response", operation="read_only")
        def unknown_send(project_id, session_id, prompt):
            self.host.send_calls.append(session_id)
            return HostSession(project_id=project_id, session_id=session_id, title="", status="unknown")
        self.host.send_prompt = unknown_send
        with self.assertRaises(DispatchError):
            self.manager.dispatch("task-unknown-dispatch-response", "執行", "read_only")
        self.assertEqual(self.manager.get_session("task-unknown-dispatch-response").state, "dispatch_unknown")
        self.assertEqual(len(self.host.send_calls), 1)

    def test_session_binding_mismatch_blocks_reuse(self):
        self.identify("task-binding-mismatch")
        self.allocate("task-binding-mismatch")
        state_path = Path(self.tempdir.name) / "state.json"
        data = json.loads(state_path.read_text(encoding="utf-8"))
        session_id = data["tasks"]["task-binding-mismatch"]["session_id"]
        data["sessions"][session_id]["worker_id"] = "wrong-worker"
        state_path.write_text(json.dumps(data), encoding="utf-8")
        restarted = SessionManager(self.host, state_path, default_model_id=MODEL_ID)
        with self.assertRaises(StaleSessionError):
            restarted.allocate_session("task-binding-mismatch", initialization_prompt="重用")
        self.assertEqual(len(self.host.create_calls), 1)

    def test_verify_result_rejects_dispatch_in_progress(self):
        self.identify("task-verify-race")
        self.allocate("task-verify-race")
        self.manager.verify_permissions("task-verify-race", operation="read_only")
        self.manager.dispatch("task-verify-race", "執行", "read_only")
        session_id = self.manager.get_session("task-verify-race").session_id
        with self.manager.store.transaction() as data:
            data["sessions"][session_id]["state"] = "dispatching"
            data["tasks"]["task-verify-race"]["state"] = "dispatching"
        self.host.sessions[session_id].status = "Idle"
        with self.assertRaises(ResultVerificationError):
            self.manager.verify_result("task-verify-race", verifier=lambda session: True)
        self.assertEqual(self.manager.get_session("task-verify-race").state, "dispatching")

    def test_wait_rejects_dispatch_in_progress(self):
        self.identify("task-wait-race")
        self.allocate("task-wait-race")
        self.manager.verify_permissions("task-wait-race", operation="read_only")
        self.manager.dispatch("task-wait-race", "執行", "read_only")
        session_id = self.manager.get_session("task-wait-race").session_id
        with self.manager.store.transaction() as data:
            data["sessions"][session_id]["state"] = "dispatching"
            data["tasks"]["task-wait-race"]["state"] = "dispatching"
        self.host.wait_for_session = lambda project_id, session_id, timeout_seconds: HostSession(
            project_id=project_id, session_id=session_id, title="", status="Idle"
        )
        with self.assertRaises(StaleSessionError):
            self.manager.wait("task-wait-race")
        self.assertEqual(self.manager.get_session("task-wait-race").state, "dispatching")

    def test_bionic_model_list_checks_availability(self):
        def caller(name, args):
            if name == "models.list":
                return f"{MODEL_ID}\nName: NemoChonk\n"
            if name == "models.get_info":
                raise HostError("model unavailable")
            raise HostError("unexpected")
        adapter = BionicToolAdapter(caller, capabilities=bionic_capabilities())
        models = adapter.list_models()
        self.assertEqual(len(models), 1)
        self.assertFalse(models[0].available)

    def test_archive_blocks_dispatch_during_host_archive(self):
        self.identify("task-archive-race")
        self.allocate("task-archive-race")
        self.manager.verify_permissions("task-archive-race", operation="read_only")
        self.manager.dispatch("task-archive-race", "執行", "read_only")
        self.manager.wait("task-archive-race")
        self.manager.verify_result("task-archive-race", verifier=lambda session: True)
        def archive_with_race(project_id, session_id):
            try:
                self.manager.dispatch("task-archive-race", "封存期間重送", "read_only")
            except Exception:
                pass
            return HostSession(project_id=project_id, session_id=session_id, title="", status="Archived", archived=True)
        self.host.archive_session = archive_with_race
        self.manager.archive("task-archive-race")
        self.assertEqual(len(self.host.send_calls), 1)
        self.assertTrue(self.manager.get_session("task-archive-race").archived)

    def test_dispatch_write_requires_isolated_worktree(self):
        with tempfile.TemporaryDirectory() as directory:
            repository = Path(directory) / "repo"
            repository.mkdir()
            import subprocess
            subprocess.run(["git", "init", "-q", str(repository)], check=True)
            subprocess.run(["git", "-C", str(repository), "config", "user.email", "fixture@example.invalid"], check=True)
            subprocess.run(["git", "-C", str(repository), "config", "user.name", "Test"], check=True)
            (repository / "README.md").write_text("test\n", encoding="utf-8")
            subprocess.run(["git", "-C", str(repository), "add", "README.md"], check=True)
            subprocess.run(["git", "-C", str(repository), "commit", "-qm", "initial"], check=True)
            manager = SessionManager(self.host, Path(directory) / "state.json", default_model_id=MODEL_ID)
            manager.identify_task(task_id="task-write-no-worktree", contract="寫入", project_id="project-test", repository=str(repository))
            manager.allocate_session(task_id="task-write-no-worktree", initialization_prompt="建立")
            manager.verify_permissions("task-write-no-worktree", operation="write")
            with self.assertRaises(WorkspaceIsolationError):
                manager.dispatch("task-write-no-worktree", "寫入", "write")
            self.assertEqual(self.host.send_calls, [])

    def test_cli_allocate_creates_worktree_for_write_task(self):
        with tempfile.TemporaryDirectory() as directory:
            repository = Path(directory) / "repo"
            repository.mkdir()
            import subprocess
            subprocess.run(["git", "init", "-q", str(repository)], check=True)
            subprocess.run(["git", "-C", str(repository), "config", "user.email", "fixture@example.invalid"], check=True)
            subprocess.run(["git", "-C", str(repository), "config", "user.name", "Test"], check=True)
            (repository / "README.md").write_text("test\n", encoding="utf-8")
            subprocess.run(["git", "-C", str(repository), "add", "README.md"], check=True)
            subprocess.run(["git", "-C", str(repository), "commit", "-qm", "initial"], check=True)
            state_path = Path(directory) / "cli-state.json"
            with patch("swarm_runtime.cli._adapter", return_value=self.host):
                with redirect_stdout(io.StringIO()):
                    result = cli_main([
                        "--state", str(state_path), "allocate", "--task-id", "task-cli-write",
                        "--contract", "寫入", "--project", "project-test", "--repository", str(repository), "--write-scope",
                    ])
            self.assertEqual(result, 0)
            data = json.loads(state_path.read_text(encoding="utf-8"))
            task = data["tasks"]["task-cli-write"]
            workspace = data["workspaces"][task["workspace_id"]]
            self.assertTrue(workspace["worktree"])
            self.assertTrue(Path(workspace["path"]).is_dir())
            self.assertEqual(workspace["task_id"], "task-cli-write")

    def test_cancel_rejects_archived_session(self):
        self.identify("task-cancel-archived")
        self.allocate("task-cancel-archived")
        session_id = self.manager.get_session("task-cancel-archived").session_id
        with self.manager.store.transaction() as data:
            data["sessions"][session_id]["archived"] = True
            data["sessions"][session_id]["state"] = "archived"
            data["tasks"]["task-cancel-archived"]["state"] = "archived"
        self.host.sessions[session_id].status = "Archived"
        self.host.sessions[session_id].archived = True
        with self.assertRaises(StaleSessionError):
            self.manager.cancel("task-cancel-archived")
        self.assertTrue(self.manager.get_session("task-cancel-archived").archived)

    def test_explicit_cloud_model_requires_explicit_authorization(self):
        cloud_id = "cloud:example/authorized-model"
        self.host.models = [ModelInfo(model_id=cloud_id, name="Authorized cloud", local=False, available=True)]
        manager = SessionManager(
            self.host, Path(self.tempdir.name) / "cloud.json", default_model_id=cloud_id, allow_cloud=True
        )
        self.assertEqual(manager.preflight_model().model_id, cloud_id)
        unauthorized = SessionManager(
            self.host, Path(self.tempdir.name) / "cloud-denied.json", default_model_id=cloud_id
        )
        with self.assertRaises(PreflightError):
            unauthorized.preflight_model()

    def test_permission_requery_cannot_overwrite_running_dispatch(self):
        self.identify("task-permission-race")
        self.allocate("task-permission-race")
        self.manager.verify_permissions("task-permission-race", operation="read_only")
        self.manager.dispatch("task-permission-race", "執行", "read_only")
        with self.assertRaises(StaleSessionError):
            self.manager.verify_permissions("task-permission-race", operation="write")
        self.assertEqual(self.manager.get_session("task-permission-race").state, "running")
        self.assertEqual(self.manager.get_task("task-permission-race").state, "running")

    def test_permission_verification_updates_session_and_task_states(self):
        self.identify("task-permission-state")
        self.allocate("task-permission-state")
        self.manager.verify_permissions("task-permission-state", operation="read_only")
        self.assertEqual(self.manager.get_session("task-permission-state").state, "permission_verified")
        self.assertEqual(self.manager.get_task("task-permission-state").state, "permission_verified")

    def test_bionic_capabilities_are_not_hardcoded_as_verified(self):
        capabilities = bionic_capabilities()
        self.assertEqual(capabilities.session_creation, CapabilityState.UNKNOWN)
        self.assertEqual(capabilities.task_dispatch, CapabilityState.UNKNOWN)
        self.assertEqual(capabilities.session_archive, CapabilityState.UNKNOWN)

    def test_bionic_detect_capabilities_uses_read_only_probes(self):
        def caller(name, args):
            if name == "models.list":
                return f"{MODEL_ID}\nName: NemoChonk\n"
            if name == "models.get_info":
                return "Name: NemoChonk\n"
            if name == "introspection.list_sessions":
                return "project-live/session-live probe"
            raise HostError("unexpected")
        adapter = BionicToolAdapter(caller)
        capabilities = adapter.detect_capabilities("project-live")
        self.assertEqual(capabilities.model_listing, CapabilityState.SUPPORTED)
        self.assertEqual(capabilities.session_status_inspection, CapabilityState.SUPPORTED)
        self.assertEqual(capabilities.session_creation, CapabilityState.UNKNOWN)
        self.assertEqual(capabilities.concurrent_execution, CapabilityState.UNKNOWN)


if __name__ == "__main__":
    unittest.main()
