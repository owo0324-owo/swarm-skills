"""swarm-it lifecycle 的命令列入口。

Host bridge（Host 橋接程式）必須由使用者設定；本命令列不假造 bionic_tool 的 shell 可用性。
"""
from __future__ import annotations

import argparse
from dataclasses import asdict
import hashlib
import json
import os
from pathlib import Path
import shlex
import subprocess
import sys

from .host import BionicToolAdapter, CapabilityUnavailable, CommandToolCaller, HostSession
from .manager import ResultVerificationError, SessionManager


def _adapter() -> BionicToolAdapter:
    command = os.environ.get("SWARM_BIONIC_TOOL_COMMAND", "").strip()
    if not command:
        raise CapabilityUnavailable("請設定 SWARM_BIONIC_TOOL_COMMAND 為已驗證的 Host bridge；目前不自動假設命令存在。")
    return BionicToolAdapter(CommandToolCaller(command))


def _json(value) -> str:
    def convert(item):
        if hasattr(item, "value"):
            return item.value
        if hasattr(item, "__dict__"):
            return asdict(item)
        raise TypeError(type(item).__name__)
    return json.dumps(value, ensure_ascii=False, default=convert, indent=2, sort_keys=True)


def verify_delivery_artifact(result_file: str, expected_sha256: str) -> bool:
    if len(expected_sha256) != 64 or any(character not in "0123456789abcdefABCDEF" for character in expected_sha256):
        raise ValueError("expected_sha256 必須是 64 位十六進位雜湊。")
    path = Path(result_file)
    if not path.is_file():
        raise ResultVerificationError("交付 artefact 不存在或不是一般檔案。")
    actual = hashlib.sha256(path.read_bytes()).hexdigest()
    if actual != expected_sha256.lower():
        raise ResultVerificationError("交付 artefact 的 SHA-256 與預期值不一致。")
    return True


def run_result_verifier(command: str, task_id: str, session: HostSession, result_file: str | None = None) -> bool:
    if not command.strip():
        raise ValueError("verifier-command 不能為空。")
    environment = os.environ.copy()
    environment["SWARM_TASK_ID"] = task_id
    environment["SWARM_SESSION_ID"] = session.session_id
    environment["SWARM_HOST_STATUS"] = session.status
    if result_file:
        environment["SWARM_RESULT_FILE"] = result_file
    arguments = shlex.split(command)
    if not arguments:
        raise ValueError("verifier-command 必須包含可執行命令。")
    try:
        completed = subprocess.run(
            arguments,
            capture_output=True,
            text=True,
            timeout=120,
            env=environment,
            check=False,
        )
    except subprocess.TimeoutExpired as error:
        raise ResultVerificationError("獨立 verifier 逾時，結果不能視為驗收。") from error
    if completed.returncode != 0:
        detail = completed.stderr.strip() or completed.stdout.strip()
        raise ResultVerificationError(f"獨立 verifier 拒絕交付結果：{detail}")
    return True


def _manager(args) -> SessionManager:
    return SessionManager(
        _adapter(),
        Path(args.state),
        max_workers=args.max_workers,
        default_model_id=args.model,
    )


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="swarm-it Session lifecycle")
    parser.add_argument("--state", default="runtime-state/swarm-it.json")
    parser.add_argument("--model", default=None)
    parser.add_argument("--max-workers", type=int, default=2)
    subparsers = parser.add_subparsers(dest="command", required=True)

    capabilities = subparsers.add_parser("capabilities")
    capabilities.add_argument("--project", default=None)
    models = subparsers.add_parser("models")
    allocate = subparsers.add_parser("allocate")
    allocate.add_argument("--task-id", required=True)
    allocate.add_argument("--contract", required=True)
    allocate.add_argument("--project", default="self")
    allocate.add_argument("--initialization-prompt", default="只建立 Session，不要執行任務或修改檔案。")
    dispatch = subparsers.add_parser("dispatch")
    dispatch.add_argument("--task-id", required=True)
    dispatch.add_argument("--prompt", required=True)
    dispatch.add_argument("--operation", default="read_only")
    wait = subparsers.add_parser("wait")
    wait.add_argument("--task-id", required=True)
    wait.add_argument("--timeout", type=int, default=30)
    verify = subparsers.add_parser("verify")
    verify.add_argument("--task-id", required=True)
    verify.add_argument("--verifier-command", required=True)
    verify.add_argument("--result-file")
    verify.add_argument("--expected-sha256")
    archive = subparsers.add_parser("archive")
    archive.add_argument("--task-id", required=True)
    status = subparsers.add_parser("status")
    status.add_argument("--task-id", required=True)
    args = parser.parse_args(argv)
    try:
        if args.command == "capabilities":
            print(_json(_adapter().detect_capabilities(args.project)))
        elif args.command == "models":
            print(_json([asdict(model) for model in _adapter().list_models()]))
        elif args.command == "allocate":
            manager = _manager(args)
            manager.identify_task(args.task_id, args.contract, args.project)
            manager.allocate_session(args.task_id, args.initialization_prompt)
            manager.verify_permissions(args.task_id, "read_only")
            print(_json({"task": asdict(manager.get_task(args.task_id)), "session": asdict(manager.get_session(args.task_id))}))
        elif args.command == "dispatch":
            manager = _manager(args)
            print(_json(asdict(manager.dispatch(args.task_id, args.prompt, args.operation))))
        elif args.command == "wait":
            manager = _manager(args)
            print(_json(asdict(manager.wait(args.task_id, args.timeout))))
        elif args.command == "verify":
            if bool(args.result_file) != bool(args.expected_sha256):
                raise ValueError("result-file 與 expected-sha256 必須成對提供。")
            manager = _manager(args)
            def verifier(session: HostSession) -> bool:
                if args.result_file:
                    verify_delivery_artifact(args.result_file, args.expected_sha256)
                return run_result_verifier(args.verifier_command, args.task_id, session, args.result_file)
            manager.verify_result(args.task_id, verifier)
            print(_json(asdict(manager.get_session(args.task_id))))
        elif args.command == "archive":
            manager = _manager(args)
            print(_json(asdict(manager.archive(args.task_id))))
        elif args.command == "status":
            manager = _manager(args)
            print(_json({"task": asdict(manager.get_task(args.task_id)), "session": asdict(manager.get_session(args.task_id))}))
        return 0
    except Exception as error:
        print(f"ERROR: {error}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
