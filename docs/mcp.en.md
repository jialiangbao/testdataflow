# TestDataFlow MCP Server

TestDataFlow ships a lightweight, **read-only MCP (Model Context Protocol) server** so AI agents such as Claude Code, Claude Desktop, and Cursor can read test runs, failure logs, and cases directly from TestDataFlow for failure triage, test-fix suggestions, and quality trend analysis.

- Zero extra dependencies: MCP stdio transport and JSON-RPC 2.0 are implemented with the Python standard library
- Read-only: only an API key with the `read` scope is required; no test data is modified
- Failure-focused: one call returns failed results, messages, tracebacks, stdout/stderr, and related cases
- Trend-focused: returns chronological pass rates and recurring failures across recent runs

> The MCP server does not call an LLM itself. It exposes real TestDataFlow data to an MCP client; reasoning and fix suggestions are produced by Claude or another AI client.

## Requirements

1. A running TestDataFlow instance, for example `http://127.0.0.1:8000`
2. A `read`-scope API key created on the **API Keys** page (create a dedicated read-only key instead of reusing a write key)
3. Python 3.12+ and `uv` on the machine, or an installed `testdataflow` package

## Run the Server

Set the environment variables:

```bash
export TDF_BASE_URL="http://127.0.0.1:8000"
export TDF_API_KEY="<your-read-api-key>"
```

From a source checkout:

```bash
uv run --project /path/to/testdataflow tdf-mcp
```

Equivalent commands:

```bash
# Run as a module
PYTHONPATH=/path/to/testdataflow/src python -m testdataflow.mcp_server

# If the testdataflow package is installed
tdf-mcp
```

The server communicates over stdin/stdout and does not write normal logs to stdout. Set the optional `TDF_TIMEOUT` environment variable to change the API timeout in seconds (default: 20).

> Windows example: `uv run --project E:\path\to\testdataflow tdf-mcp`. Never put a real API key in a repository, README, or screenshot.

## Claude Code

Add the server from a terminal (replace the path and API key):

```bash
claude mcp add testdataflow \
  -e TDF_BASE_URL=http://127.0.0.1:8000 \
  -e TDF_API_KEY=<your-read-api-key> \
  -- uv run --project /path/to/testdataflow tdf-mcp
```

Check registration:

```bash
claude mcp list
```

Then ask Claude Code questions such as:

```text
Read the latest test run for TestDataFlow project 1, analyze the failures, and suggest fixes using the case repository.
```

```text
Analyze the pass-rate trend for the last 10 runs of project 1, identify recurring failures, and produce a quality trend report.
```

```text
Help me decide whether these failures are more likely product defects, test script issues, or environment problems. Cite the specific logs and matched cases.
```

## Claude Desktop and Other MCP Clients

Add a stdio server to the client configuration. Claude Desktop configuration files are usually located at:

- Windows: `%APPDATA%\Claude\claude_desktop_config.json`
- macOS: `~/Library/Application Support/Claude/claude_desktop_config.json`

Example:

```json
{
  "mcpServers": {
    "testdataflow": {
      "command": "uv",
      "args": ["run", "--project", "/path/to/testdataflow", "tdf-mcp"],
      "env": {
        "TDF_BASE_URL": "http://127.0.0.1:8000",
        "TDF_API_KEY": "<your-read-api-key>"
      }
    }
  }
}
```

If `testdataflow` is installed in the environment, set `"command": "tdf-mcp"` and remove `args`.

On Windows, use forward slashes in paths inside `args`, or properly escape backslashes in the JSON string.

## Available Tools

| Tool | Purpose | Common arguments |
| --- | --- | --- |
| `list_projects` | List projects with IDs, case counts, run counts, and latest run time | none |
| `list_test_runs` | List recent runs of a project | `project_id`, `limit`, `name_contains` |
| `get_test_run` | Get one run's details, summary, and class breakdown | `run_id` |
| `list_run_results` | List results with optional status or query filters | `run_id`, `status`, `query`, `include_logs` |
| `get_run_failures` | Return failed/error results with tracebacks, stdout, and stderr | `run_id`, `limit`, `max_log_chars` |
| `search_cases` | Search cases by keyword, tag, automation flag, or module | `project_id`, `query`, `tag`, `automated`, `folder` |
| `get_case` | Get one case with preconditions, steps, tags, and priority | `case_id` |
| `get_failure_context` | One-shot run summary, failures with logs, and matching cases | `project_id`, optional `run_id`, `max_failures`, `include_cases` |
| `get_quality_trend` | Chronological run summaries, pass-rate trend, average/best/worst runs | `project_id`, `run_limit` |
| `get_failure_trends` | Top recurring failed tests across recent runs and recent messages | `project_id`, `run_limit`, `top` |

### How `get_failure_context` Works

This is the primary tool for AI failure triage:

1. Resolves the target run from `project_id` and optional `run_id`; uses the latest run when `run_id` is omitted
2. Loads the run summary and `failed` / `error` results, including `message`, `content`, `system_out`, `system_err`, and `properties`
3. Loads the project case repository and heuristically matches cases by `node_id`, `identifier`, class name, and case name, returning `preconditions`, `steps`, and `tags`
4. Truncates logs longer than `max_log_chars` to keep responses manageable

TestDataFlow intentionally has **no case-result mapping table**, so `matched_cases` are heuristic matches that may be empty or match cases with the same name. Keep that uncertainty in any conclusion.

## Read-Only and Security Boundaries

- The MCP server only calls read endpoints; it does not need or use the `write` scope
- The API key is read from the environment and is never logged or returned to the AI client
- Full logs are not returned by default; tools that return logs truncate them to `max_log_chars`
- Keep the MCP server on localhost or a trusted network, use a dedicated read-only key, and revoke keys you no longer use
- Do not commit real API keys, database files, or business logs to Git

## Verification and Development

Run MCP server tests:

```bash
uv run pytest -q tests/test_mcp_server.py
```

To smoke-test the stdio protocol manually, send JSON-RPC lines:

```json
{"jsonrpc":"2.0","id":1,"method":"initialize","params":{"protocolVersion":"2025-06-18","capabilities":{}}}
{"jsonrpc":"2.0","id":2,"method":"tools/list","params":{}}
{"jsonrpc":"2.0","id":3,"method":"tools/call","params":{"name":"list_projects","arguments":{}}}
```

## Known Limitations

- Pass rate follows TestDataFlow semantics and excludes `skipped` results
- `get_failure_trends` fetches at most 200 results per status per run; capped fetches are reported in `truncated_results`
- The server uses stdio transport and is intended for local desktop AI clients; for remote access use an SSH tunnel or a controlled gateway
