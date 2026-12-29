# TestDataFlow MCP Launch Kit — English

## 67-second demo

[Watch the 67-second MCP demo](../../assets/videos/testdataflow-mcp-short-en.mp4)

**Video description / alt text:** A short product tour showing TestDataFlow's project overview, ten read-only MCP tools, AI-assisted failure context, quality trend and recurring-failure analysis, and the Claude Code setup command.

## Show HN

**Title:** Show HN: TestDataFlow – a read-only MCP server for test failures and quality trends

**Body:**

Hi HN,

I built TestDataFlow, a lightweight, self-hosted place for manual test cases and CI results (FastAPI + SQLite, Apache-2.0). I recently added a read-only MCP server so MCP-capable AI clients can query test data directly.

The `get_failure_context` tool returns a run summary, failed/error results, logs, and heuristically matched cases in one call. `get_quality_trend` compares recent runs, and `get_failure_trends` finds tests that fail repeatedly. It only needs a `read`-scope API key and never changes test data. The AI client does the reasoning; TestDataFlow provides the structured evidence.

The server has no extra Python dependencies and runs over MCP stdio. There is a 67-second demo and setup guide in the repo:

- Repo: https://github.com/jialiangbao/testdataflow
- MCP guide: https://github.com/jialiangbao/testdataflow/blob/main/docs/mcp.en.md
- Demo: https://github.com/jialiangbao/testdataflow/blob/main/assets/videos/testdataflow-mcp-short-en.mp4

I would especially appreciate feedback on the failure-context tool, the heuristic case matching, and what evidence an AI agent should receive before suggesting a test fix.

## Reddit — r/softwaretesting

**Title:** I added a read-only MCP server to a small test data center so AI agents can inspect real CI failures

**Body:**

I built TestDataFlow (FastAPI + SQLite, Apache-2.0) to keep manual cases and CI results in one lightweight, self-hosted app. It now has a read-only MCP server for Claude Code, Claude Desktop, Cursor, and other MCP clients.

The main tool, `get_failure_context`, returns a run summary, failed results, logs, and matching cases together. There are also tools for pass-rate trends and recurring failures across runs. It uses a `read`-scope API key and does not modify tests or results; the AI client provides the analysis.

I made a short demo and documented setup here:

- https://github.com/jialiangbao/testdataflow
- https://github.com/jialiangbao/testdataflow/blob/main/docs/mcp.en.md
- https://github.com/jialiangbao/testdataflow/blob/main/assets/videos/testdataflow-mcp-short-en.mp4

Would love feedback from people using AI for test triage: what context would make the suggestions more actionable, and what should stay out of the prompt?

## Reddit — r/selfhosted

**Title:** TestDataFlow: a small self-hosted test data center with a read-only MCP server

**Body:**

TestDataFlow is a single FastAPI + SQLite app for manual cases and JUnit/JSON CI results. I added an optional stdio MCP server with read-only tools for projects, runs, failure logs, case search, pass-rate trends, and recurring failures. It needs only a TestDataFlow API key with the `read` scope and has no extra Python dependencies.

It is Apache-2.0 licensed and runs with Docker Compose. The AI client uses the MCP tools; TestDataFlow itself does not call an LLM.

- Repo: https://github.com/jialiangbao/testdataflow
- MCP setup: https://github.com/jialiangbao/testdataflow/blob/main/docs/mcp.en.md
- Short demo: https://github.com/jialiangbao/testdataflow/blob/main/assets/videos/testdataflow-mcp-short-en.mp4

I am interested in feedback on the self-hosting experience and whether the read-only boundary is clear enough.

## LinkedIn / Bluesky / X

> I added a read-only MCP server to TestDataFlow, a lightweight self-hosted test data center (FastAPI + SQLite, Apache-2.0). AI clients can now read real CI failures, logs, matching cases, pass-rate trends, and recurring failures—without write access. The MCP server exposes structured data; your AI client does the reasoning. 67-sec demo + setup: https://github.com/jialiangbao/testdataflow

## Suggested release sequence

1. Post the demo and short text on LinkedIn/Bluesky/X, pointing to the MCP guide and repository.
2. Share the r/softwaretesting draft, tailoring it to the community rules and avoiding duplicate cross-posts on the same day.
3. Post the Show HN draft when available to answer questions and discuss the design tradeoffs.
4. Share the r/selfhosted draft separately, focused on deployment footprint and the read-only security boundary.

Do not promise automatic code changes: the current integration reads context and supports AI analysis/fix suggestions; applying a change remains the responsibility of the AI client and developer.
