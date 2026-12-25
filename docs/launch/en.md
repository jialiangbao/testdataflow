# TestDataFlow v0.1.0 — English launch copy

## Article title options

- I Built a Lightweight Self-Hosted Test Data Center with FastAPI and SQLite (Apache-2.0)
- TestDataFlow: A Lightweight Self-Hosted Test Data Center for Manual Cases and CI Results
- Why I Built a Small Test Data Center Instead of Deploying Another Heavy Test Platform

## Dev.to / Hashnode article draft

For a long time, test data has been split across too many places: manual cases in documents, automated results in Jenkins or GitHub Actions, failure logs in CI output, and reports in Allure. When someone asks a simple question such as "How many manual and automated cases does this project have, and what happened in the latest run?", the answer requires jumping between tools.

I built **TestDataFlow**, a lightweight, self-hosted test data center, to make that workflow smaller and easier to maintain. It is written in Python with FastAPI, SQLAlchemy, and SQLite, and ships with Docker Compose support. Version 0.1.0 is now open source under the Apache License 2.0:

- Repository: https://github.com/jialiangbao/testdataflow
- Release: https://github.com/jialiangbao/testdataflow/releases/tag/v0.1.0
- Container image: `ghcr.io/jialiangbao/testdataflow:0.1.0`

## What TestDataFlow does

TestDataFlow puts projects, a module-based test case repository, manual test runs, and execution results into one focused workspace.

- **Manual cases**: organize cases with nested modules, tags, priorities, preconditions, steps, and expected results.
- **Manual runs**: select all project cases or a filtered subset; each run keeps a snapshot of the selected case IDs.
- **Automated results**: import JUnit XML or submit JSON results through a REST API without setting up case mappings first.
- **Idempotent updates**: results are updated by public identity and iteration, so repeated imports and appended reports do not create duplicates.
- **Useful result views**: passed/failed/error/skipped counts, pass rate excluding skipped results, duration, breakdown by class, failure details, standard output/error, JUnit properties, and Allure report links.
- **API keys**: scoped `read` and `write` keys for Jenkins, CI jobs, and custom scripts.
- **Account security**: profile editing, password changes, session revocation after password changes, and product version display.
- **Bilingual UI**: persistent Simplified Chinese / English switching and responsive layouts.

![TestDataFlow project overview](https://github.com/jialiangbao/testdataflow/blob/main/assets/screenshots/en/project-overview.png?raw=true)

## Why another test tool?

Allure Report is excellent for rich report presentation. ReportPortal is powerful for larger automation reporting workflows. Kiwi TCMS and TestLink cover deeper test management processes. But those tools assume different deployment costs and workflows.

TestDataFlow focuses on a smaller problem:

> A test team wants a self-hosted place to keep manual cases and CI results together, without running Elasticsearch, a message queue, and a multi-service platform.

That is why the default deployment is a single FastAPI application plus SQLite and a Docker Compose file. You can also run the prebuilt image from GitHub Container Registry.

## Quick start

```bash
git clone https://github.com/jialiangbao/testdataflow.git
cd testdataflow
cp .env.example .env
# Edit .env and set TDF_SECRET_KEY and TDF_ADMIN_PASSWORD
docker compose up -d --build
```

Or pull the release image:

```bash
docker pull ghcr.io/jialiangbao/testdataflow:0.1.0
```

See the README for the complete `docker run` and Docker Compose instructions.

## CI integration

Upload a pytest JUnit report:

```bash
python -m pytest --junitxml=test-results/junit.xml

curl --fail-with-body \
  "$TDF_URL/api/v1/projects/1/runs/import" \
  -H "Authorization: Bearer $TDF_TOKEN" \
  --form-string "name=nightly-main" \
  --form "files=@test-results/junit.xml;type=application/xml"
```

Write JSON results directly:

```bash
curl --fail-with-body \
  "$TDF_URL/api/v1/runs/3/results" \
  -H "Authorization: Bearer $TDF_TOKEN" \
  -H "Content-Type: application/json" \
  --data '[{"name":"test_login","node_id":"tests::test_login","status":"passed","duration_ms":1200}]'
```

There is also a companion automation repository with pytest, Playwright, Jenkins dynamic case selection, TestDataFlow case synchronization, and Allure reporting:

https://github.com/jialiangbao/autotest-testdataflow

## MCP server for AI agents

TestDataFlow now includes a zero-dependency, read-only MCP server (`tdf-mcp`) that connects Claude Code, Claude Desktop, Cursor, and other MCP-capable clients to real test data:

- `get_failure_context`: returns the run summary, failed/error results, tracebacks, stdout/stderr, and heuristically matched cases from the case repository
- `get_quality_trend`: returns chronological pass-rate trends, average, best, and worst runs
- `get_failure_trends`: finds tests that fail repeatedly across recent runs
- Requires only a `read`-scope API key and never modifies test data

```bash
claude mcp add testdataflow \
  -e TDF_BASE_URL=http://127.0.0.1:8000 \
  -e TDF_API_KEY=<your-read-api-key> \
  -- uv run --project /path/to/testdataflow tdf-mcp
```

See `docs/mcp.en.md` for the full tool list and Claude Desktop configuration. This turns AI agents from a vague roadmap item into something you can run against real failures today.

## Who is it for?

- Small QA teams or solo developers who want a self-hosted test case and result center
- Teams with both manual cases and automated CI results
- Intranet, offline, or resource-constrained environments
- Demos, teaching, internal tooling, or early-stage test platforms

It is intentionally not a full enterprise ALM, multi-tenant permission system, or large-scale analytics warehouse.

## Feedback and contribution

TestDataFlow is at version 0.1.0 and under active development. Feedback on real workflows is especially valuable:

- Try it and open an issue: https://github.com/jialiangbao/testdataflow/issues
- Start a discussion: https://github.com/jialiangbao/testdataflow/discussions
- Read the contribution guide: https://github.com/jialiangbao/testdataflow/blob/main/CONTRIBUTING.md

If this project is useful to you, a Star helps more testers discover it. Pull requests for CI examples, documentation, translations, and improvements are welcome.

## Show HN draft

**Title:** Show HN: TestDataFlow – Lightweight self-hosted test data center (FastAPI + SQLite)

**Body:**

Hi HN,

I built TestDataFlow, a small self-hosted test data center for teams that keep manual cases and CI test results in separate places.

It combines a module-based case repository, manual test runs, JUnit XML / JSON result ingestion, API keys, pass-rate analysis, and bilingual UI in one FastAPI + SQLite app. It also ships a read-only MCP server (`tdf-mcp`) so AI agents can pull failed results, logs, matched cases, and quality trends directly from TestDataFlow. The default Docker Compose setup has no external services; there is also a prebuilt GHCR image.

It is Apache-2.0 licensed. I would be grateful for feedback on the data model, deployment footprint, and CI integration workflow. The repo is here: https://github.com/jialiangbao/testdataflow

## Reddit drafts

Use these as starting points and follow each subreddit's self-promotion rules.

### r/selfhosted

**Title:** TestDataFlow – a lightweight self-hosted test data center (FastAPI + SQLite, Apache-2.0)

**Body:**

I wanted a small self-hosted place for manual test cases and JUnit/JSON CI results that did not require running Elasticsearch, a message queue, or a multi-service stack. TestDataFlow is a single FastAPI app with SQLite by default, Docker Compose support, and a v0.1.0 GHCR image.

It includes a module-based case repository, manual runs, JUnit/JSON import, API keys, pass-rate summaries, failure details/logs, and a read-only MCP server for AI-agent failure analysis. It is not a full ALM platform; the goal is lightweight self-hosting.

Repo: https://github.com/jialiangbao/testdataflow

I would appreciate feedback on deployment ergonomics, backup/upgrade workflow, and missing self-hosted features.

### r/softwaretesting

**Title:** I built a small self-hosted test data center for manual cases and JUnit results

**Body:**

Sharing a project I built for a common test workflow problem: manual cases live in one place, automated results in another, and answering basic questions requires checking several tools.

TestDataFlow is an Apache-2.0 FastAPI + SQLite app with a case repository, manual runs, JUnit XML/JSON result ingestion, failure/log details, pass rates excluding skipped results, API keys for CI, and a read-only MCP server for AI-agent failure triage and quality trends. It ships with Docker Compose and a prebuilt image.

Repo and screenshots: https://github.com/jialiangbao/testdataflow

I would love feedback from QA/test engineering folks on what is missing for real team usage.

### r/Python

**Title:** TestDataFlow: a lightweight test data center built with FastAPI and SQLite (Apache-2.0)

**Body:**

I released v0.1.0 of TestDataFlow, a small FastAPI + SQLAlchemy + SQLite application for managing test cases, manual runs, JUnit/JSON results, API keys, and CI reporting.

It has a bilingual Chinese/English UI, Docker Compose deployment, and a GHCR image. The repository also links to a companion pytest + Playwright + Jenkins automation example.

Feedback on architecture, API design, and deployment is welcome: https://github.com/jialiangbao/testdataflow
