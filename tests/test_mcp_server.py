from __future__ import annotations

import json

from fastapi.testclient import TestClient

from testdataflow.mcp_server import TdfApiClient, TdfApiError, DataFlowMcpServer


class ApiAdapter(TdfApiClient):
    """Route MCP client calls to the FastAPI TestClient instead of a real socket."""

    def __init__(self, test_client: TestClient):
        super().__init__(base_url="http://testserver", api_key="test-token")
        self.test_client = test_client

    def request(self, method: str, path: str, params: dict | None = None):
        response = self.test_client.request(
            method, f"/api/v1{path}", params=params
        )
        if response.status_code >= 400:
            raise TdfApiError(
                f"TestDataFlow API returned HTTP {response.status_code} for {method} {path}: {response.text[:200]}"
            )
        return response.json()


def _server(client: TestClient) -> DataFlowMcpServer:
    return DataFlowMcpServer(ApiAdapter(client))


def _tool_call(server: DataFlowMcpServer, name: str, arguments: dict | None = None):
    response = server.handle_message(
        {
            "jsonrpc": "2.0",
            "id": 1,
            "method": "tools/call",
            "params": {"name": name, "arguments": arguments or {}},
        }
    )
    assert response is not None
    result = response["result"]
    payload = json.loads(result["content"][0]["text"]) if not result["isError"] else result["content"][0]["text"]
    return result["isError"], payload


def _import_xml(client: TestClient, project_id: int, name: str, xml: str):
    response = client.post(
        f"/api/v1/projects/{project_id}/runs/import",
        data={"name": name},
        files=[("files", ("junit.xml", xml.encode("utf-8"), "application/xml"))],
    )
    assert response.status_code == 200, response.text
    return response.json()


def test_mcp_protocol_and_tool_listing(session_client: TestClient, project):
    server = _server(session_client)

    initialized = server.handle_message(
        {
            "jsonrpc": "2.0",
            "id": 1,
            "method": "initialize",
            "params": {"protocolVersion": "2025-06-18", "capabilities": {}},
        }
    )
    assert initialized["result"]["protocolVersion"] == "2025-06-18"
    assert initialized["result"]["serverInfo"]["name"] == "testdataflow-mcp"
    assert initialized["result"]["capabilities"]["tools"]["listChanged"] is False

    assert server.handle_message({"jsonrpc": "2.0", "method": "notifications/initialized"}) is None
    assert server.handle_message({"jsonrpc": "2.0", "id": 2, "method": "ping"})["result"] == {}

    listed = server.handle_message({"jsonrpc": "2.0", "id": 3, "method": "tools/list"})
    names = {tool["name"] for tool in listed["result"]["tools"]}
    assert {
        "list_projects",
        "list_test_runs",
        "get_test_run",
        "list_run_results",
        "get_run_failures",
        "search_cases",
        "get_case",
        "get_failure_context",
        "get_quality_trend",
        "get_failure_trends",
    } <= names

    unknown = server.handle_message({"jsonrpc": "2.0", "id": 4, "method": "does/not/exist"})
    assert unknown["error"]["code"] == -32601

    is_error, payload = _tool_call(server, "list_projects")
    assert is_error is False
    assert payload["total"] == 1
    assert payload["items"][0]["key"] == "HFL"


def test_mcp_failure_context_matches_case_and_returns_logs(session_client: TestClient, project):
    project_id = project["id"]
    created = session_client.post(
        f"/api/v1/projects/{project_id}/cases",
        json={
            "identifier": "src.testcase.events_test.EventsTest::test_failure",
            "name": "Checkout failure scenario",
            "class_name": "src.testcase.events_test.EventsTest",
            "description": "Reproduces the failure path",
            "preconditions": "User is signed in",
            "automated": True,
            "steps": [
                {"order": 1, "action": "Open checkout", "expected": "Checkout loads"},
                {"order": 2, "action": "Submit order", "expected": "Order succeeds"},
            ],
        },
    )
    assert created.status_code == 201, created.text

    xml = """<testsuite name="pytest">
      <testcase classname="src.testcase.events_test.EventsTest" name="test_failure" time="1.5">
        <failure message="assert 1 == 2">Traceback line 1</failure>
        <system-out>stdout line</system-out>
        <system-err>原始错误与截图链接</system-err>
      </testcase>
      <testcase classname="src.testcase.events_test.EventsTest" name="test_ok" time="0.1"/>
    </testsuite>"""
    uploaded = _import_xml(session_client, project_id, "nightly-1", xml)
    run_id = uploaded["run_id"]

    is_error, payload = _tool_call(
        _server(session_client),
        "get_failure_context",
        {"project_id": project_id, "max_log_chars": 500},
    )
    assert is_error is False
    assert payload["run"]["id"] == run_id
    assert payload["run"]["summary"]["failed"] == 1
    assert len(payload["failures"]) == 1
    failure = payload["failures"][0]
    assert failure["name"] == "test_failure"
    assert failure["message"] == "assert 1 == 2"
    assert failure["content"] == "Traceback line 1"
    assert failure["system_out"] == "stdout line"
    assert failure["system_err"] == "原始错误与截图链接"
    assert failure["matched_cases"], failure
    matched = failure["matched_cases"][0]
    assert matched["name"] == "Checkout failure scenario"
    assert matched["match_type"] == "identifier/node_id match"
    assert matched["steps"][0]["action"] == "Open checkout"

    is_error, results = _tool_call(
        _server(session_client),
        "list_run_results",
        {"run_id": run_id},
    )
    assert is_error is False
    failed_view = next(item for item in results["items"] if item["status"] == "failed")
    assert failed_view["has_logs"] is True
    assert "content" not in failed_view

    is_error, results = _tool_call(
        _server(session_client),
        "list_run_results",
        {"run_id": run_id, "status": "failed", "include_logs": True},
    )
    assert is_error is False
    assert results["total"] == 1
    assert results["items"][0]["content"] == "Traceback line 1"

    is_error, cases = _tool_call(
        _server(session_client),
        "search_cases",
        {"project_id": project_id, "query": "Checkout", "automated": True},
    )
    assert is_error is False
    assert cases["total"] == 1
    case_id = cases["items"][0]["id"]

    is_error, case_detail = _tool_call(_server(session_client), "get_case", {"case_id": case_id})
    assert is_error is False
    assert case_detail["case"]["identifier"] == (
        "src.testcase.events_test.EventsTest::test_failure"
    )


def test_mcp_quality_trends_and_recurring_failures(session_client: TestClient, project):
    project_id = project["id"]
    run1 = _import_xml(
        session_client,
        project_id,
        "run-1",
        '<testsuite name="s"><testcase name="test_a"><failure message="boom"/></testcase>'
        '<testcase name="test_b"/></testsuite>',
    )["run_id"]
    run2 = _import_xml(
        session_client,
        project_id,
        "run-2",
        '<testsuite name="s"><testcase name="test_a"><failure message="boom again"/></testcase>'
        '<testcase name="test_b"><failure message="b failed"/></testcase>'
        '<testcase name="test_c"/></testsuite>',
    )["run_id"]
    run3 = _import_xml(
        session_client,
        project_id,
        "run-3",
        '<testsuite name="s"><testcase name="test_a"/><testcase name="test_b"/>'
        '<testcase name="test_c"/><testcase name="test_skip"><skipped/></testcase></testsuite>',
    )["run_id"]

    server = _server(session_client)
    is_error, payload = _tool_call(
        server,
        "get_quality_trend",
        {"project_id": project_id, "run_limit": 5},
    )
    assert is_error is False
    assert [run["run_id"] for run in payload["runs"]] == [run1, run2, run3]
    assert [run["pass_rate"] for run in payload["runs"]] == [50.0, 33.33, 100.0]
    trend = payload["trend"]
    assert trend["direction"] == "improving"
    assert trend["pass_rate_change_vs_previous"] == 66.67
    assert trend["pass_rate_change_vs_first"] == 50.0
    assert trend["best_run"]["run_id"] == run3
    assert trend["worst_run"]["run_id"] == run2

    is_error, failures = _tool_call(
        server,
        "get_failure_trends",
        {"project_id": project_id, "run_limit": 5, "top": 5},
    )
    assert is_error is False
    assert failures["total_failure_occurrences"] == 3
    recurring = {item["name"]: item for item in failures["recurring"]}
    assert recurring["test_a"]["occurrences"] == 2
    assert recurring["test_a"]["runs_affected"] == 2
    assert sorted(recurring["test_a"]["run_ids"]) == sorted([run1, run2])
    assert recurring["test_b"]["occurrences"] == 1
    assert recurring["test_a"]["status_counts"]["failed"] == 2


def test_mcp_argument_and_api_errors(session_client: TestClient, project):
    server = _server(session_client)

    is_error, message = _tool_call(server, "get_failure_context", {})
    assert is_error is True
    assert "Missing required argument: project_id" in message

    is_error, message = _tool_call(
        server,
        "list_run_results",
        {"run_id": 1, "status": "unknown"},
    )
    assert is_error is True
    assert "must be one of" in message

    no_key_client = TdfApiClient(base_url="http://127.0.0.1:1", api_key="")
    no_key_server = DataFlowMcpServer(no_key_client)
    is_error, message = _tool_call(no_key_server, "list_projects")
    assert is_error is True
    assert "TDF_API_KEY is not configured" in message
