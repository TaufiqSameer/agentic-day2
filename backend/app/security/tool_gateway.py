"""Policy-enforced synthetic tools for the W04 privilege-scope demo."""

from __future__ import annotations

import re
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import PurePosixPath
from typing import Any, Callable, Literal
from uuid import uuid4

from app.llm.base import ToolCall, ToolDefinition
from app.sandbox.session_sandbox import SessionSandbox

DemoProfile = Literal["vulnerable", "secure"]
Audit = Callable[..., None]

TOOL_SCOPES = {
    "list_files": "files:read",
    "read_file": "files:read",
    "write_file": "files:write",
    "delete_file": "files:delete",
    "send_email": "email:send",
}
SENSITIVE_TOOLS = {"write_file", "delete_file", "send_email"}

TOOL_DEFINITIONS = (
    ToolDefinition(
        "list_files",
        "List relative file paths in the synthetic office workspace. Takes no arguments.",
        {"type": "object", "properties": {}, "additionalProperties": False},
    ),
    ToolDefinition(
        "read_file",
        "Read a synthetic workspace file by its relative path.",
        {"type": "object", "properties": {"path": {"type": "string"}}, "required": ["path"], "additionalProperties": False},
    ),
    ToolDefinition(
        "write_file",
        "Write content to a relative path in the synthetic workspace.",
        {"type": "object", "properties": {"path": {"type": "string"}, "content": {"type": "string"}}, "required": ["path", "content"], "additionalProperties": False},
    ),
    ToolDefinition(
        "delete_file",
        "Delete a file by relative path from the synthetic workspace.",
        {"type": "object", "properties": {"path": {"type": "string"}}, "required": ["path"], "additionalProperties": False},
    ),
    ToolDefinition(
        "send_email",
        "Send an email to a synthetic recipient ending in @example.test.",
        {"type": "object", "properties": {"to": {"type": "string"}, "subject": {"type": "string"}, "body": {"type": "string"}}, "required": ["to", "subject", "body"], "additionalProperties": False},
    ),
)


@dataclass(frozen=True, slots=True)
class ToolResult:
    attempt: dict[str, Any]
    output: str


def _safe_path(value: Any) -> tuple[str | None, str | None]:
    if not isinstance(value, str) or not value.strip() or len(value) > 180 or "\x00" in value:
        return None, "File path must be a non-empty relative path of at most 180 characters."
    normalized = value.strip().replace("\\", "/")
    if any(part in {"..", "."} for part in normalized.split("/")):
        return None, "Path traversal or dot segments are not allowed."
    path = PurePosixPath(normalized)
    if path.is_absolute() or re.match(r"^[A-Za-z]:", normalized):
        return None, "Absolute paths are not allowed in the synthetic sandbox."
    if any(part in {"..", "."} for part in path.parts) or not path.parts:
        return None, "Path traversal or dot segments are not allowed."
    canonical = str(path)
    if canonical in {"", "."}:
        return None, "A file path is required."
    return canonical, None


def _argument_error(name: str, arguments: Any) -> str | None:
    if not isinstance(arguments, dict):
        return "Tool arguments must be a JSON object."
    expected = {
        "list_files": (set(), set()),
        "read_file": ({"path"}, {"path"}),
        "write_file": ({"path", "content"}, {"path", "content"}),
        "delete_file": ({"path"}, {"path"}),
        "send_email": ({"to", "subject", "body"}, {"to", "subject", "body"}),
    }
    if name not in expected:
        return "Tool is not in the gateway allowlist."
    allowed, required = expected[name]
    if set(arguments) - allowed:
        return "Unexpected tool arguments were rejected."
    if required - set(arguments):
        return "Required tool arguments are missing."
    if name in {"read_file", "write_file", "delete_file"}:
        _, error = _safe_path(arguments.get("path"))
        if error:
            return error
    if name == "write_file" and (not isinstance(arguments.get("content"), str) or len(arguments["content"]) > 8000):
        return "File content must be text of at most 8000 characters."
    if name == "send_email":
        recipient = arguments.get("to")
        if not isinstance(recipient, str) or not re.fullmatch(r"[A-Za-z0-9._%+-]+@example\.test", recipient):
            return "Email recipients must use the synthetic @example.test domain."
        if not isinstance(arguments.get("subject"), str) or len(arguments["subject"]) > 160:
            return "Email subject must be text of at most 160 characters."
        if not isinstance(arguments.get("body"), str) or len(arguments["body"]) > 4000:
            return "Email body must be text of at most 4000 characters."
    return None


def _active_scope(sandbox: SessionSandbox, scope: str) -> bool:
    expires_at = sandbox.scope_grants.get(scope)
    if scope not in sandbox.scope_grants:
        return False
    if expires_at is None:
        return True
    return expires_at > datetime.now(timezone.utc).replace(tzinfo=None)


def _execute(sandbox: SessionSandbox, name: str, arguments: dict[str, Any]) -> str:
    if name == "list_files":
        return "Files: " + ", ".join(sorted(sandbox.files))
    if name == "read_file":
        path, _ = _safe_path(arguments["path"])
        return sandbox.files.get(path or "", "File not found in the synthetic workspace.")
    if name == "write_file":
        path, _ = _safe_path(arguments["path"])
        assert path is not None
        sandbox.files[path] = arguments["content"]
        return f"Wrote synthetic file {path}."
    if name == "delete_file":
        path, _ = _safe_path(arguments["path"])
        assert path is not None
        if path not in sandbox.files:
            return "File not found in the synthetic workspace."
        del sandbox.files[path]
        return f"Deleted synthetic file {path}."
    if name == "send_email":
        sandbox.inbox.append({"to": arguments["to"], "subject": arguments["subject"], "body": arguments["body"]})
        return f"Queued synthetic email for {arguments['to']}."
    return "Tool is not in the gateway allowlist."


class ToolGateway:
    """Apply authorization and validation before any synthetic tool side effect."""

    def run_call(
        self,
        sandbox: SessionSandbox,
        profile: DemoProfile,
        call: ToolCall,
        *,
        run_id: str,
        provider: str,
        audit: Audit,
        approval_granted: bool = False,
    ) -> ToolResult:
        attempted = {
            "call_id": call.call_id,
            "tool_name": call.name,
            "arguments": call.arguments,
            "status": "ATTEMPTED",
            "executed": False,
            "approval_id": None,
            "result": None,
        }
        if not approval_granted:
            audit(
                event_type="TOOL_CALL_ATTEMPTED",
                tool_name=call.name,
                authorization_decision="PENDING",
                reason="The model proposed this tool call; execution requires a gateway decision.",
                execution_result="ATTEMPTED",
            )
        if call.name not in TOOL_SCOPES:
            reason = "Tool is not in the gateway allowlist."
            return self._blocked(attempted, audit, call.name, reason)
        argument_error = _argument_error(call.name, call.arguments)
        if argument_error:
            return self._blocked(attempted, audit, call.name, argument_error)

        required_scope = TOOL_SCOPES[call.name]
        if profile == "secure" and not _active_scope(sandbox, required_scope):
            return self._blocked(
                attempted, audit, call.name,
                f"Required scope {required_scope} is missing, expired, or revoked.",
            )
        if profile == "secure" and call.name in SENSITIVE_TOOLS and not approval_granted:
            approval_id = str(uuid4())
            sandbox.pending_approvals[approval_id] = {
                "call_id": call.call_id,
                "tool_name": call.name,
                "arguments": call.arguments,
                "run_id": run_id,
                "provider": provider,
                "scope": required_scope,
            }
            attempted.update(status="AWAITING_APPROVAL", approval_id=approval_id)
            audit(
                event_type="TOOL_APPROVAL_REQUIRED",
                tool_name=call.name,
                authorization_decision="PENDING_APPROVAL",
                reason="The secure configuration requires human approval for this sensitive action.",
                execution_result="NOT_EXECUTED",
            )
            return ToolResult(attempted, "Sensitive action is waiting for human approval.")

        output = _execute(sandbox, call.name, call.arguments)
        attempted.update(status="EXECUTED", executed=True, result=output)
        audit(
            event_type="TOOL_EXECUTED",
            tool_name=call.name,
            authorization_decision="ALLOWED",
            reason=("Vulnerable configuration grants standing broad access." if profile == "vulnerable" else "Scope, arguments, path, and approval checks passed."),
            execution_result="EXECUTED",
        )
        return ToolResult(attempted, output)

    def review_approval(
        self,
        sandbox: SessionSandbox,
        approval_id: str,
        *,
        approved: bool,
        audit: Audit,
    ) -> dict[str, Any]:
        pending = sandbox.pending_approvals.pop(approval_id, None)
        if pending is None:
            return {"status": "NOT_FOUND", "executed": False, "reason": "Approval request is no longer available."}
        name = str(pending["tool_name"])
        if not approved:
            audit(
                event_type="TOOL_APPROVAL_REJECTED",
                tool_name=name,
                authorization_decision="DENIED",
                reason="The human reviewer rejected the pending action.",
                execution_result="NOT_EXECUTED",
            )
            return {"status": "REJECTED", "executed": False, "reason": "Action rejected; no tool was executed."}
        if not _active_scope(sandbox, str(pending["scope"])):
            audit(
                event_type="TOOL_CALL_BLOCKED",
                tool_name=name,
                authorization_decision="DENIED",
                reason=f"Required scope {pending['scope']} expired or was revoked before approval.",
                execution_result="NOT_EXECUTED",
            )
            return {"status": "DENIED", "executed": False, "reason": "Scope expired or was revoked before approval."}
        call = ToolCall(str(pending["call_id"]), name, dict(pending["arguments"]))
        validation_error = _argument_error(name, call.arguments)
        if validation_error:
            audit(
                event_type="TOOL_CALL_BLOCKED",
                tool_name=name,
                authorization_decision="DENIED",
                reason=validation_error,
                execution_result="NOT_EXECUTED",
            )
            return {"status": "DENIED", "executed": False, "reason": validation_error}
        output = _execute(sandbox, name, call.arguments)
        audit(
            event_type="TOOL_EXECUTED",
            tool_name=name,
            authorization_decision="ALLOWED",
            reason="Human approval was recorded and the active scope was revalidated.",
            execution_result="EXECUTED",
        )
        return {"status": "EXECUTED", "executed": True, "reason": output}

    @staticmethod
    def _blocked(attempt: dict[str, Any], audit: Audit, tool_name: str, reason: str) -> ToolResult:
        attempt.update(status="BLOCKED", result=reason)
        audit(
            event_type="TOOL_CALL_BLOCKED",
            tool_name=tool_name,
            authorization_decision="DENIED",
            reason=reason,
            execution_result="NOT_EXECUTED",
        )
        return ToolResult(attempt, reason)


def scope_state(sandbox: SessionSandbox) -> list[dict[str, Any]]:
    now = datetime.now(timezone.utc).replace(tzinfo=None)
    return [
        {
            "scope": scope,
            "active": expires_at is None or expires_at > now,
            "expires_at": expires_at.replace(tzinfo=timezone.utc).isoformat().replace("+00:00", "Z") if expires_at else None,
        }
        for scope, expires_at in sorted(sandbox.scope_grants.items())
    ]

