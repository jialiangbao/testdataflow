"""Read-only MCP server exposing TestDataFlow test results to AI agents.

The server implements the MCP stdio transport with newline-delimited JSON-RPC
and uses only the Python standard library, so it can run next to TestDataFlow
without installing extra packages.

Configuration:
    TDF_BASE_URL  Base URL of TestDataFlow (default: http://127.0.0.1:8000)
    TDF_API_KEY   API key with the `read` scope
    TDF_TIMEOUT   HTTP timeout in seconds (default: 20)
"""

from __future__ import annotations

import json
import os
import sys
import traceback
import urllib.error
import urllib.parse
import urllib.request
from typing import Any, Callable

from . import __version__

DEFAULT_BASE_URL = "http://127.0.0.1:8000"
DEFAULT_TIMEOUT = 20.0
SERVER_NAME = "testdataflow-mcp"
SUPPORTED_PROTOCOL_VERSIONS = ("2025-06-18", "2025-03-26", "2024-11-05")
RESULT_STATUSES = ("passed", "failed", "error", "skipped")


class TdfApiError(RuntimeError):
    """Raised when TestDataFlow is unreachable or returns an error."""


class ToolError(ValueError):
    """Raised for invalid tool arguments or unsupported operations."""


class TdfApiClient:
    def __init__(
        self,
        base_url: str | None = None,
        api_key: str | None = None,
        timeout: float | None = None,
    ) -> None:
        self.base_url = (
            base_url or os.getenv("TDF_BASE_URL") or DEFAULT_BASE_URL
        ).rstrip("/")
        if self.base_url.endswith("/api/v1"):
            self.base_url = self.base_url[: -len("/api/v1")]
        self.api_key = api_key if api_key is not None else os.getenv("TDF_API_KEY", "")
        if timeout is None:
            try:
                timeout = float(os.getenv("TDF_TIMEOUT", str(DEFAULT_TIMEOUT)))
            except ValueError:
                timeout = DEFAULT_TIMEOUT
        self.timeout = timeout

    def request(
        self, method: str, path: str, params: dict[str, Any] | None = None
    ) -> Any:
        if not self.api_key:
            raise TdfApiError(
                "TDF_API_KEY is not configured. Create an API key with the read "
                "scope in TestDataFlow, then set TDF_API_KEY for this MCP server."
            )
        query = {
            key: ("true" if value is True else "false" if value is False else value)
            for key, value in (params or {}).items()
            if value is not None
        }
        url = f"{self.base_url}/api/v1{path}"
        if query:
            url = f"{url}?{urllib.parse.urlencode(query)}"
        request = urllib.request.Request(url, method=method)
        request.add_header("Accept", "application/json")
        request.add_header("Authorization", f"Bearer {self.api_key}")
        try:
            with urllib.request.urlopen(request, timeout=self.timeout) as response:
                payload = response.read().decode("utf-8")
        except urllib.error.HTTPError as exc:
            body = exc.read().decode("utf-8", errors="replace")
            detail = body[:300]
            try:
                data = json.loads(body)
                if isinstance(data, dict):
                    detail = str(data.get("message") or data.get("detail") or detail)
            except json.JSONDecodeError:
                pass
            raise TdfApiError(
                f"TestDataFlow API returned HTTP {exc.code} for {method} {path}: {detail}"
            ) from None
        except urllib.error.URLError as exc:
            raise TdfApiError(
                f"Cannot reach TestDataFlow at {self.base_url}: {exc.reason}"
            ) from None
        except TimeoutError:
            raise TdfApiError(
                f"Request to TestDataFlow timed out after {self.timeout:g}s"
            ) from None
        if not payload.strip():
            return None
        try:
            return json.loads(payload)
        except json.JSONDecodeError as exc:
            raise TdfApiError(f"TestDataFlow returned invalid JSON: {exc}") from None

    def get(self, path: str, params: dict[str, Any] | None = None) -> Any:
        return self.request("GET", path, params)


def _require_int(args: dict[str, Any], name: str) -> int:
    if name not in args or args[name] is None:
        raise ToolError(f"Missing required argument: {name}")
    value = args[name]
    if isinstance(value, bool):
        raise ToolError(f"Argument '{name}' must be an integer")
    if isinstance(value, float) and not value.is_integer():
        raise ToolError(f"Argument '{name}' must be an integer")
    try:
        return int(value)
    except (TypeError, ValueError):
        raise ToolError(f"Argument '{name}' must be an integer") from None


def _optional_int(
    args: dict[str, Any],
    name: str,
    default: int,
    *,
    minimum: int = 1,
    maximum: int | None = None,
) -> int:
    if name not in args or args[name] is None:
        value = default
    else:
        value = _require_int(args, name)
    if value < minimum:
        raise ToolError(f"Argument '{name}' must be >= {minimum}")
    if maximum is not None and value > maximum:
        value = maximum
    return value


def _optional_bool(args: dict[str, Any], name: str, default: bool) -> bool:
    if name not in args or args[name] is None:
        return default
    value = args[name]
    if isinstance(value, bool):
        return value
    if isinstance(value, str) and value.strip().lower() in {"true", "false"}:
        return value.strip().lower() == "true"
    raise ToolError(f"Argument '{name}' must be a boolean")


def _optional_str(args: dict[str, Any], name: str) -> str | None:
    value = args.get(name)
    if value is None:
        return None
    if not isinstance(value, str):
        raise ToolError(f"Argument '{name}' must be a string")
    value = value.strip()
    return value or None


def _truncate(value: str | None, limit: int) -> str | None:
    if value is None:
        return None
    if len(value) <= limit:
        return value
    return f"{value[:limit]}\n...[truncated {len(value) - limit} chars]"


def _norm(value: Any) -> str:
    return str(value or "").strip().lower()


def _case_view(case: dict[str, Any]) -> dict[str, Any]:
    return {
        "id": case.get("id"),
        "identifier": case.get("identifier"),
        "name": case.get("name"),
        "class_name": case.get("class_name"),
        "module": case.get("module"),
        "folder_path": case.get("folder_path"),
        "description": case.get("description"),
        "preconditions": case.get("preconditions"),
        "steps": case.get("steps") or [],
        "tags": case.get("tags") or [],
        "automated": case.get("automated"),
        "priority": case.get("priority"),
        "source": case.get("source"),
    }


def _project_view(project: dict[str, Any]) -> dict[str, Any]:
    keys = (
        "id",
        "key",
        "name",
        "description",
        "case_count",
        "automated_case_count",
        "manual_case_count",
        "run_count",
        "latest_run_at",
        "updated_at",
    )
    return {key: project.get(key) for key in keys}


def _run_view(run: dict[str, Any]) -> dict[str, Any]:
    keys = (
        "id",
        "project_id",
        "name",
        "run_type",
        "status",
        "note",
        "allure_url",
        "metadata",
        "created_at",
        "completed_at",
        "result_count",
    )
    return {key: run.get(key) for key in keys}


def _result_view(
    result: dict[str, Any],
    *,
    include_logs: bool,
    max_log_chars: int,
) -> dict[str, Any]:
    view: dict[str, Any] = {
        "id": result.get("id"),
        "run_id": result.get("run_id"),
        "suite_name": result.get("suite_name"),
        "class_name": result.get("class_name"),
        "name": result.get("name"),
        "node_id": result.get("node_id"),
        "status": result.get("status"),
        "duration_ms": result.get("duration_ms"),
        "iteration": result.get("iteration"),
        "executed_at": result.get("executed_at"),
        "properties": result.get("properties") or {},
        "message": _truncate(
            result.get("message"), max_log_chars if include_logs else 500
        ),
    }
    if include_logs:
        view["content"] = _truncate(result.get("content"), max_log_chars)
        view["system_out"] = _truncate(result.get("system_out"), max_log_chars)
        view["system_err"] = _truncate(result.get("system_err"), max_log_chars)
    else:
        view["has_logs"] = any(
            result.get(field) for field in ("content", "system_out", "system_err")
        )
    return view


def _result_identity_keys(result: dict[str, Any]) -> set[str]:
    keys: set[str] = set()
    node_id = _norm(result.get("node_id"))
    class_name = _norm(result.get("class_name"))
    name = _norm(result.get("name"))
    for value in (node_id, f"{class_name}::{name}" if class_name and name else "", f"{class_name}.{name}" if class_name and name else ""):
        if value and not value.startswith("::") and not value.startswith("."):
            keys.add(value)
    if node_id:
        parts = node_id.split("::")
        if len(parts) >= 2:
            keys.add("::".join(parts[-2:]))
        if len(parts) >= 1:
            keys.add(parts[-1])
    return keys


def _case_identity_keys(case: dict[str, Any]) -> set[str]:
    keys: set[str] = set()
    identifier = _norm(case.get("identifier"))
    class_name = _norm(case.get("class_name"))
    name = _norm(case.get("name"))
    for value in (
        identifier,
        f"{class_name}::{name}" if class_name and name else "",
        f"{class_name}.{name}" if class_name and name else "",
    ):
        if value and not value.startswith("::") and not value.startswith("."):
            keys.add(value)
    if identifier:
        parts = identifier.split("::")
        if len(parts) >= 2:
            keys.add("::".join(parts[-2:]))
        if len(parts) >= 1:
            keys.add(parts[-1])
    return keys


def _match_cases(
    result: dict[str, Any], cases: list[dict[str, Any]], limit: int = 3
) -> list[dict[str, Any]]:
    identity_keys = _result_identity_keys(result)
    result_name = _norm(result.get("name"))
    result_node = _norm(result.get("node_id"))
    scored: list[tuple[int, int, dict[str, Any], str]] = []
    for case in cases:
        case_keys = _case_identity_keys(case)
        score = 0
        reason = ""
        if identity_keys & case_keys:
            score = 3
            reason = "identifier/node_id match"
        elif result_name and result_name == _norm(case.get("name")):
            score = 2
            reason = "name match"
        else:
            case_identifier = _norm(case.get("identifier"))
            if (
                case_identifier
                and len(case_identifier) >= 4
                and result_node
                and (case_identifier in result_node or result_node in case_identifier)
            ):
                score = 1
                reason = "partial identifier match"
        if score:
            scored.append((score, int(case.get("id") or 0), case, reason))
    scored.sort(key=lambda item: (-item[0], item[1]))
    matches = []
    seen: set[int] = set()
    for _, case_id, case, reason in scored:
        if case_id in seen:
            continue
        seen.add(case_id)
        view = _case_view(case)
        view["match_type"] = reason
        matches.append(view)
        if len(matches) >= limit:
            break
    return matches


def _fetch_failures(
    client: TdfApiClient,
    run_id: int,
    *,
    limit: int,
    max_log_chars: int,
) -> list[dict[str, Any]]:
    failures: list[dict[str, Any]] = []
    for status in ("failed", "error"):
        payload = client.get(
            f"/runs/{run_id}/results", {"status": status, "limit": limit}
        )
        for item in payload.get("items", []):
            view = _result_view(item, include_logs=True, max_log_chars=max_log_chars)
            view["failure_status"] = status
            failures.append(view)
    failures.sort(key=lambda item: (0 if item.get("failure_status") == "failed" else 1, int(item.get("id") or 0)))
    return failures[:limit]


class DataFlowMcpServer:
    def __init__(self, client: TdfApiClient | None = None) -> None:
        self.client = client or TdfApiClient()
        self.tools = self._build_tools()
        self.handlers: dict[str, Callable[[dict[str, Any]], Any]] = {
            "list_projects": self.tool_list_projects,
            "list_test_runs": self.tool_list_test_runs,
            "get_test_run": self.tool_get_test_run,
            "list_run_results": self.tool_list_run_results,
            "get_run_failures": self.tool_get_run_failures,
            "search_cases": self.tool_search_cases,
            "get_case": self.tool_get_case,
            "get_failure_context": self.tool_get_failure_context,
            "get_quality_trend": self.tool_get_quality_trend,
            "get_failure_trends": self.tool_get_failure_trends,
        }

    def _build_tools(self) -> list[dict[str, Any]]:
        return [
            {
                "name": "list_projects",
                "description": (
                    "List TestDataFlow projects with IDs, keys, case counts, run counts, "
                    "and latest run time. Call this first to discover the project_id used "
                    "by other tools. Read-only."
                ),
                "inputSchema": {
                    "type": "object",
                    "properties": {},
                    "additionalProperties": False,
                },
            },
            {
                "name": "get_failure_context",
                "description": (
                    "One-shot failure triage. Returns the selected run (or latest run), "
                    "its summary, failed and error results with messages/tracebacks/stdout/"
                    "stderr, and matching cases from the project case library (matched "
                    "heuristically by node_id/identifier/name because TestDataFlow has no "
                    "case-run mapping). Use this to analyze root causes and propose test "
                    "fixes. Read-only."
                ),
                "inputSchema": {
                    "type": "object",
                    "properties": {
                        "project_id": {"type": "integer", "minimum": 1},
                        "run_id": {
                            "type": "integer",
                            "minimum": 1,
                            "description": "Optional run ID. Omit to use the latest run.",
                        },
                        "max_failures": {
                            "type": "integer",
                            "minimum": 1,
                            "maximum": 50,
                            "default": 10,
                        },
                        "max_log_chars": {
                            "type": "integer",
                            "minimum": 500,
                            "maximum": 20000,
                            "default": 4000,
                        },
                        "include_cases": {"type": "boolean", "default": True},
                    },
                    "required": ["project_id"],
                    "additionalProperties": False,
                },
            },
            {
                "name": "get_quality_trend",
                "description": (
                    "Return chronological run summaries and pass-rate trend for a project: "
                    "latest/previous pass-rate change, direction, average, best and worst "
                    "runs. Pass rate excludes skipped results. Read-only."
                ),
                "inputSchema": {
                    "type": "object",
                    "properties": {
                        "project_id": {"type": "integer", "minimum": 1},
                        "run_limit": {
                            "type": "integer",
                            "minimum": 1,
                            "maximum": 30,
                            "default": 10,
                        },
                    },
                    "required": ["project_id"],
                    "additionalProperties": False,
                },
            },
            {
                "name": "get_failure_trends",
                "description": (
                    "Find top recurring failed/error tests across recent runs of a project, "
                    "with occurrences, affected run count, and recent failure messages. "
                    "Useful for quality trend analysis and flaky-test investigation. "
                    "Read-only."
                ),
                "inputSchema": {
                    "type": "object",
                    "properties": {
                        "project_id": {"type": "integer", "minimum": 1},
                        "run_limit": {
                            "type": "integer",
                            "minimum": 1,
                            "maximum": 20,
                            "default": 7,
                        },
                        "top": {
                            "type": "integer",
                            "minimum": 1,
                            "maximum": 30,
                            "default": 10,
                        },
                    },
                    "required": ["project_id"],
                    "additionalProperties": False,
                },
            },
            {
                "name": "list_test_runs",
                "description": (
                    "List recent test runs for a project, optionally filtered by run name. "
                    "Read-only."
                ),
                "inputSchema": {
                    "type": "object",
                    "properties": {
                        "project_id": {"type": "integer", "minimum": 1},
                        "limit": {
                            "type": "integer",
                            "minimum": 1,
                            "maximum": 50,
                            "default": 10,
                        },
                        "name_contains": {"type": "string"},
                    },
                    "required": ["project_id"],
                    "additionalProperties": False,
                },
            },
            {
                "name": "get_test_run",
                "description": (
                    "Get a test run's details (metadata, note, Allure link) and summary "
                    "counts, pass rate, and class breakdown. Read-only."
                ),
                "inputSchema": {
                    "type": "object",
                    "properties": {"run_id": {"type": "integer", "minimum": 1}},
                    "required": ["run_id"],
                    "additionalProperties": False,
                },
            },
            {
                "name": "list_run_results",
                "description": (
                    "List results in a run with optional status/query filters. Logs are "
                    "omitted by default; set include_logs=true to return content, stdout "
                    "and stderr (truncated to max_log_chars). Read-only."
                ),
                "inputSchema": {
                    "type": "object",
                    "properties": {
                        "run_id": {"type": "integer", "minimum": 1},
                        "status": {"type": "string", "enum": list(RESULT_STATUSES)},
                        "query": {"type": "string"},
                        "limit": {
                            "type": "integer",
                            "minimum": 1,
                            "maximum": 500,
                            "default": 50,
                        },
                        "offset": {"type": "integer", "minimum": 0, "default": 0},
                        "include_logs": {"type": "boolean", "default": False},
                        "max_log_chars": {
                            "type": "integer",
                            "minimum": 500,
                            "maximum": 20000,
                            "default": 2000,
                        },
                    },
                    "required": ["run_id"],
                    "additionalProperties": False,
                },
            },
            {
                "name": "get_run_failures",
                "description": (
                    "Return failed and error results of a run with failure messages, "
                    "tracebacks, stdout and stderr for diagnosis. Read-only."
                ),
                "inputSchema": {
                    "type": "object",
                    "properties": {
                        "run_id": {"type": "integer", "minimum": 1},
                        "limit": {
                            "type": "integer",
                            "minimum": 1,
                            "maximum": 100,
                            "default": 20,
                        },
                        "max_log_chars": {
                            "type": "integer",
                            "minimum": 500,
                            "maximum": 20000,
                            "default": 4000,
                        },
                    },
                    "required": ["run_id"],
                    "additionalProperties": False,
                },
            },
            {
                "name": "search_cases",
                "description": (
                    "Search the TestDataFlow case repository of a project by keyword, tag, "
                    "automation flag, or module path. Returns case metadata, preconditions "
                    "and steps. Read-only."
                ),
                "inputSchema": {
                    "type": "object",
                    "properties": {
                        "project_id": {"type": "integer", "minimum": 1},
                        "query": {"type": "string"},
                        "tag": {"type": "string"},
                        "automated": {"type": "boolean"},
                        "folder": {"type": "string"},
                        "limit": {
                            "type": "integer",
                            "minimum": 1,
                            "maximum": 100,
                            "default": 20,
                        },
                        "offset": {"type": "integer", "minimum": 0, "default": 0},
                    },
                    "required": ["project_id"],
                    "additionalProperties": False,
                },
            },
            {
                "name": "get_case",
                "description": (
                    "Get full details of one case from the case repository, including "
                    "preconditions, steps, tags and priority. Read-only."
                ),
                "inputSchema": {
                    "type": "object",
                    "properties": {"case_id": {"type": "integer", "minimum": 1}},
                    "required": ["case_id"],
                    "additionalProperties": False,
                },
            },
        ]

    # ----- tool implementations -----

    def tool_list_projects(self, args: dict[str, Any]) -> Any:
        projects = self.client.get("/projects")
        return {
            "total": len(projects),
            "items": [_project_view(project) for project in projects],
        }

    def tool_list_test_runs(self, args: dict[str, Any]) -> Any:
        project_id = _require_int(args, "project_id")
        limit = _optional_int(args, "limit", 10, minimum=1, maximum=50)
        params: dict[str, Any] = {"limit": limit}
        name_contains = _optional_str(args, "name_contains")
        if name_contains:
            params["q"] = name_contains
        payload = self.client.get(f"/projects/{project_id}/runs", params)
        items = payload.get("items", [])
        return {
            "project_id": project_id,
            "total": payload.get("total", len(items)),
            "returned": len(items),
            "items": [_run_view(run) for run in items],
        }

    def tool_get_test_run(self, args: dict[str, Any]) -> Any:
        run_id = _require_int(args, "run_id")
        run = self.client.get(f"/runs/{run_id}")
        summary = self.client.get(f"/runs/{run_id}/summary")
        return {"run": _run_view(run), "summary": summary}

    def tool_list_run_results(self, args: dict[str, Any]) -> Any:
        run_id = _require_int(args, "run_id")
        limit = _optional_int(args, "limit", 50, minimum=1, maximum=500)
        offset = _optional_int(args, "offset", 0, minimum=0)
        include_logs = _optional_bool(args, "include_logs", False)
        max_log_chars = _optional_int(
            args, "max_log_chars", 2000, minimum=500, maximum=20000
        )
        params: dict[str, Any] = {"limit": limit, "offset": offset}
        status = _optional_str(args, "status")
        if status:
            if status not in RESULT_STATUSES:
                raise ToolError(
                    f"Argument 'status' must be one of: {', '.join(RESULT_STATUSES)}"
                )
            params["status"] = status
        query = _optional_str(args, "query")
        if query:
            params["q"] = query
        payload = self.client.get(f"/runs/{run_id}/results", params)
        items = payload.get("items", [])
        return {
            "run_id": run_id,
            "total": payload.get("total", len(items)),
            "returned": len(items),
            "offset": offset,
            "include_logs": include_logs,
            "items": [
                _result_view(item, include_logs=include_logs, max_log_chars=max_log_chars)
                for item in items
            ],
        }

    def tool_get_run_failures(self, args: dict[str, Any]) -> Any:
        run_id = _require_int(args, "run_id")
        limit = _optional_int(args, "limit", 20, minimum=1, maximum=100)
        max_log_chars = _optional_int(
            args, "max_log_chars", 4000, minimum=500, maximum=20000
        )
        run = self.client.get(f"/runs/{run_id}")
        summary = self.client.get(f"/runs/{run_id}/summary")
        failures = _fetch_failures(
            self.client, run_id, limit=limit, max_log_chars=max_log_chars
        )
        return {
            "run_id": run_id,
            "run_name": run.get("name"),
            "summary": summary,
            "returned": len(failures),
            "failures": failures,
        }

    def tool_search_cases(self, args: dict[str, Any]) -> Any:
        project_id = _require_int(args, "project_id")
        limit = _optional_int(args, "limit", 20, minimum=1, maximum=100)
        offset = _optional_int(args, "offset", 0, minimum=0)
        params: dict[str, Any] = {"limit": limit, "offset": offset}
        query = _optional_str(args, "query")
        if query:
            params["q"] = query
        tag = _optional_str(args, "tag")
        if tag:
            params["tag"] = tag
        folder = _optional_str(args, "folder")
        if folder:
            params["folder"] = folder
        if "automated" in args and args["automated"] is not None:
            params["automated"] = _optional_bool(args, "automated", False)
        payload = self.client.get(f"/projects/{project_id}/cases", params)
        items = payload.get("items", [])
        return {
            "project_id": project_id,
            "total": payload.get("total", len(items)),
            "returned": len(items),
            "offset": offset,
            "items": [_case_view(case) for case in items],
        }

    def tool_get_case(self, args: dict[str, Any]) -> Any:
        case_id = _require_int(args, "case_id")
        case = self.client.get(f"/cases/{case_id}")
        detail = _case_view(case)
        detail.update(
            {
                "project_id": case.get("project_id"),
                "folder_id": case.get("folder_id"),
                "created_at": case.get("created_at"),
                "updated_at": case.get("updated_at"),
            }
        )
        return {"case": detail}

    def tool_get_failure_context(self, args: dict[str, Any]) -> Any:
        project_id = _require_int(args, "project_id")
        max_failures = _optional_int(
            args, "max_failures", 10, minimum=1, maximum=50
        )
        max_log_chars = _optional_int(
            args, "max_log_chars", 4000, minimum=500, maximum=20000
        )
        include_cases = _optional_bool(args, "include_cases", True)
        project = self.client.get(f"/projects/{project_id}")

        if "run_id" in args and args["run_id"] is not None:
            run_id = _require_int(args, "run_id")
            run = self.client.get(f"/runs/{run_id}")
            if int(run.get("project_id") or 0) != project_id:
                raise ToolError(
                    f"Run {run_id} does not belong to project {project_id}"
                )
        else:
            runs = self.client.get(
                f"/projects/{project_id}/runs", {"limit": 1}
            )
            items = runs.get("items", [])
            if not items:
                return {
                    "project": _project_view(project),
                    "run": None,
                    "failures": [],
                    "message": "No test runs found for this project.",
                }
            run = items[0]
            run_id = int(run["id"])

        summary = self.client.get(f"/runs/{run_id}/summary")
        failures = _fetch_failures(
            self.client, run_id, limit=max_failures, max_log_chars=max_log_chars
        )

        cases: list[dict[str, Any]] = []
        cases_total = 0
        if include_cases and failures:
            case_payload = self.client.get(
                f"/projects/{project_id}/cases", {"limit": 500}
            )
            cases_total = int(case_payload.get("total") or 0)
            cases = case_payload.get("items", [])
            for failure in failures:
                failure["matched_cases"] = _match_cases(failure, cases)

        result: dict[str, Any] = {
            "project": _project_view(project),
            "run": {**_run_view(run), "summary": summary},
            "failures": failures,
            "returned_failures": len(failures),
            "case_library_total": cases_total if (include_cases and failures) else None,
            "notes": [
                "TestDataFlow intentionally has no case-result mapping table; matched_cases are heuristic matches by identifier/node_id/name.",
                "Pass rate excludes skipped results.",
            ],
        }
        if cases_total > len(cases):
            result["notes"].append(
                f"Only the first {len(cases)} of {cases_total} cases were scanned for matching."
            )
        if not failures:
            result["message"] = "No failed or error results in this run."
        return result

    def tool_get_quality_trend(self, args: dict[str, Any]) -> Any:
        project_id = _require_int(args, "project_id")
        run_limit = _optional_int(args, "run_limit", 10, minimum=1, maximum=30)
        project = self.client.get(f"/projects/{project_id}")
        runs_payload = self.client.get(
            f"/projects/{project_id}/runs", {"limit": run_limit}
        )
        items = runs_payload.get("items", [])
        chronological = list(reversed(items))
        records = []
        for run in chronological:
            summary = self.client.get(f"/runs/{run['id']}/summary")
            records.append(
                {
                    "run_id": run["id"],
                    "name": run.get("name"),
                    "run_type": run.get("run_type"),
                    "status": run.get("status"),
                    "created_at": run.get("created_at"),
                    "completed_at": run.get("completed_at"),
                    "total": summary.get("total", 0),
                    "passed": summary.get("passed", 0),
                    "failed": summary.get("failed", 0),
                    "error": summary.get("error", 0),
                    "skipped": summary.get("skipped", 0),
                    "pass_rate": summary.get("pass_rate", 0.0),
                    "duration_ms": summary.get("duration_ms", 0),
                    "included_in_trend": bool(summary.get("total", 0) > 0),
                }
            )

        evaluated = [record for record in records if record["included_in_trend"]]
        trend: dict[str, Any] = {
            "evaluated_runs": len(evaluated),
            "direction": "no_data",
            "pass_rate_change_vs_previous": None,
            "pass_rate_change_vs_first": None,
            "average_pass_rate": None,
            "best_run": None,
            "worst_run": None,
        }
        if evaluated:
            latest = evaluated[-1]
            trend["latest_run_id"] = latest["run_id"]
            trend["latest_pass_rate"] = latest["pass_rate"]
            trend["average_pass_rate"] = round(
                sum(item["pass_rate"] for item in evaluated) / len(evaluated), 2
            )
            best = max(evaluated, key=lambda item: item["pass_rate"])
            worst = min(evaluated, key=lambda item: item["pass_rate"])
            trend["best_run"] = {
                "run_id": best["run_id"],
                "name": best["name"],
                "pass_rate": best["pass_rate"],
            }
            trend["worst_run"] = {
                "run_id": worst["run_id"],
                "name": worst["name"],
                "pass_rate": worst["pass_rate"],
            }
            trend["pass_rate_change_vs_first"] = round(
                latest["pass_rate"] - evaluated[0]["pass_rate"], 2
            )
            if len(evaluated) >= 2:
                previous = evaluated[-2]
                change = round(latest["pass_rate"] - previous["pass_rate"], 2)
                trend["previous_run_id"] = previous["run_id"]
                trend["previous_pass_rate"] = previous["pass_rate"]
                trend["pass_rate_change_vs_previous"] = change
                if change >= 0.5:
                    trend["direction"] = "improving"
                elif change <= -0.5:
                    trend["direction"] = "declining"
                else:
                    trend["direction"] = "stable"
            else:
                trend["direction"] = "baseline"

        return {
            "project": _project_view(project),
            "runs": records,
            "trend": trend,
            "notes": [
                "Runs are ordered chronologically from oldest to newest.",
                "Pass rate excludes skipped results; empty runs are excluded from trend calculations.",
            ],
        }

    def tool_get_failure_trends(self, args: dict[str, Any]) -> Any:
        project_id = _require_int(args, "project_id")
        run_limit = _optional_int(args, "run_limit", 7, minimum=1, maximum=20)
        top = _optional_int(args, "top", 10, minimum=1, maximum=30)
        project = self.client.get(f"/projects/{project_id}")
        runs_payload = self.client.get(
            f"/projects/{project_id}/runs", {"limit": run_limit}
        )
        chronological = list(reversed(runs_payload.get("items", [])))
        groups: dict[str, dict[str, Any]] = {}
        truncated_runs: list[dict[str, Any]] = []
        examined_runs = []
        for run in chronological:
            run_id = int(run["id"])
            examined_runs.append(
                {
                    "run_id": run_id,
                    "name": run.get("name"),
                    "status": run.get("status"),
                    "created_at": run.get("created_at"),
                }
            )
            for status in ("failed", "error"):
                payload = self.client.get(
                    f"/runs/{run_id}/results", {"status": status, "limit": 200}
                )
                items = payload.get("items", [])
                total = int(payload.get("total") or len(items))
                if total > len(items):
                    truncated_runs.append(
                        {
                            "run_id": run_id,
                            "status": status,
                            "returned": len(items),
                            "total": total,
                        }
                    )
                for item in items:
                    key = (
                        _norm(item.get("node_id"))
                        or f"{_norm(item.get('class_name'))}::{_norm(item.get('name'))}"
                        or str(item.get("id"))
                    )
                    display_name = item.get("name") or key
                    group = groups.get(key)
                    if group is None:
                        group = {
                            "test_key": key,
                            "name": display_name,
                            "class_name": item.get("class_name"),
                            "node_id": item.get("node_id"),
                            "occurrences": 0,
                            "run_ids": set(),
                            "status_counts": {"failed": 0, "error": 0},
                            "runs": [],
                        }
                        groups[key] = group
                    group["occurrences"] += 1
                    group["run_ids"].add(run_id)
                    group["status_counts"][status] = (
                        group["status_counts"].get(status, 0) + 1
                    )
                    group["runs"].append(
                        {
                            "run_id": run_id,
                            "run_name": run.get("name"),
                            "status": status,
                            "iteration": item.get("iteration"),
                            "duration_ms": item.get("duration_ms"),
                            "message": _truncate(item.get("message"), 300),
                        }
                    )

        recurring = []
        for group in groups.values():
            recurring.append(
                {
                    "test_key": group["test_key"],
                    "name": group["name"],
                    "class_name": group["class_name"],
                    "node_id": group["node_id"],
                    "occurrences": group["occurrences"],
                    "runs_affected": len(group["run_ids"]),
                    "run_ids": sorted(group["run_ids"]),
                    "status_counts": group["status_counts"],
                    "runs": group["runs"],
                }
            )
        recurring.sort(
            key=lambda item: (
                -item["runs_affected"],
                -item["occurrences"],
                item["test_key"],
            )
        )
        return {
            "project": _project_view(project),
            "runs_examined": examined_runs,
            "total_failure_occurrences": sum(item["occurrences"] for item in recurring),
            "returned": min(len(recurring), top),
            "recurring": recurring[:top],
            "truncated_results": truncated_runs,
            "notes": [
                "Frequencies count failed and error result rows, including separate iterations.",
                "Results per status and run are capped at 200; truncated_results lists any capped fetches.",
            ],
        }

    # ----- MCP protocol -----

    def _error(self, message_id: Any, code: int, message: str) -> dict[str, Any]:
        return {
            "jsonrpc": "2.0",
            "id": message_id,
            "error": {"code": code, "message": message},
        }

    def _result(self, message_id: Any, result: Any) -> dict[str, Any]:
        return {"jsonrpc": "2.0", "id": message_id, "result": result}

    def handle_message(self, message: Any) -> dict[str, Any] | None:
        if not isinstance(message, dict):
            return self._error(None, -32600, "Invalid Request")
        message_id = message.get("id")
        method = message.get("method")
        if not isinstance(method, str):
            if message_id is None:
                return None
            return self._error(message_id, -32600, "Invalid Request")
        if method.startswith("notifications/"):
            return None
        if method == "initialize":
            params = message.get("params") or {}
            requested = params.get("protocolVersion") if isinstance(params, dict) else None
            protocol = (
                requested
                if requested in SUPPORTED_PROTOCOL_VERSIONS
                else SUPPORTED_PROTOCOL_VERSIONS[0]
            )
            return self._result(
                message_id,
                {
                    "protocolVersion": protocol,
                    "capabilities": {"tools": {"listChanged": False}},
                    "serverInfo": {"name": SERVER_NAME, "version": __version__},
                    "instructions": (
                        "Read-only MCP server for TestDataFlow. Start with list_projects "
                        "to get project_id, use get_failure_context to read a run's failed "
                        "results, logs and matching cases, and use get_quality_trend or "
                        "get_failure_trends for quality analysis. Only use IDs returned by tools."
                    ),
                },
            )
        if method == "ping":
            return self._result(message_id, {})
        if method == "tools/list":
            return self._result(message_id, {"tools": self.tools})
        if method == "tools/call":
            params = message.get("params")
            if not isinstance(params, dict):
                return self._error(message_id, -32602, "Invalid params")
            name = params.get("name")
            arguments = params.get("arguments")
            if arguments is None:
                arguments = {}
            if not isinstance(name, str) or not isinstance(arguments, dict):
                return self._error(message_id, -32602, "Invalid params")
            handler = self.handlers.get(name)
            if handler is None:
                return self._result(
                    message_id,
                    {
                        "content": [
                            {"type": "text", "text": f"Unknown tool: {name}"}
                        ],
                        "isError": True,
                    },
                )
            try:
                data = handler(arguments)
                text = json.dumps(data, ensure_ascii=False, indent=2)
                return self._result(
                    message_id,
                    {
                        "content": [{"type": "text", "text": text}],
                        "isError": False,
                    },
                )
            except ToolError as exc:
                return self._result(
                    message_id,
                    {
                        "content": [{"type": "text", "text": f"Tool error: {exc}"}],
                        "isError": True,
                    },
                )
            except TdfApiError as exc:
                return self._result(
                    message_id,
                    {
                        "content": [
                            {"type": "text", "text": f"TestDataFlow API error: {exc}"}
                        ],
                        "isError": True,
                    },
                )
            except Exception as exc:  # pragma: no cover - defensive protocol boundary
                traceback.print_exc(file=sys.stderr)
                return self._result(
                    message_id,
                    {
                        "content": [
                            {"type": "text", "text": f"Internal error: {exc}"}
                        ],
                        "isError": True,
                    },
                )
        if message_id is None:
            return None
        return self._error(message_id, -32601, f"Method not found: {method}")

    def run(self) -> None:
        stdin = getattr(sys.stdin, "buffer", sys.stdin)
        stdout = getattr(sys.stdout, "buffer", sys.stdout)

        def write_response(response: dict[str, Any]) -> None:
            data = (json.dumps(response, ensure_ascii=False) + "\n").encode("utf-8")
            if hasattr(stdout, "write"):
                stdout.write(data)
                stdout.flush()

        for raw_line in stdin:
            if isinstance(raw_line, bytes):
                line = raw_line.decode("utf-8", errors="replace").strip()
            else:
                line = str(raw_line).strip()
            if not line:
                continue
            try:
                message = json.loads(line)
            except json.JSONDecodeError:
                write_response(self._error(None, -32700, "Parse error"))
                continue
            response = self.handle_message(message)
            if response is not None:
                write_response(response)


def main() -> int:
    DataFlowMcpServer().run()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
