<div align="center">

# TestDataFlow

[简体中文](README.md) · **English**

[![GitHub stars](https://img.shields.io/github/stars/jialiangbao/testdataflow?style=social)](https://github.com/jialiangbao/testdataflow/stargazers)
[![GitHub forks](https://img.shields.io/github/forks/jialiangbao/testdataflow?style=social)](https://github.com/jialiangbao/testdataflow/network/members)
[![PRs welcome](https://img.shields.io/badge/PRs-welcome-brightgreen.svg)](https://github.com/jialiangbao/testdataflow/pulls)
[![License: Apache 2.0](https://img.shields.io/badge/License-Apache%202.0-blue.svg)](LICENSE)
[![Latest release](https://img.shields.io/github/v/release/jialiangbao/testdataflow?display_name=tag)](https://github.com/jialiangbao/testdataflow/releases)
[![Python 3.12+](https://img.shields.io/badge/Python-3.12%2B-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![SQLite](https://img.shields.io/badge/SQLite-embedded-003B57?logo=sqlite&logoColor=white)](https://www.sqlite.org/)
[![Docker Compose](https://img.shields.io/badge/Docker%20Compose-ready-2496ED?logo=docker&logoColor=white)](docker-compose.yml)

**A lightweight, self-hosted test data center**

Manage projects, module-based test cases, manual test runs, and automated execution results in one workspace, so manual testing and CI data stay clear and searchable.

Python 3.12+ · FastAPI · SQLAlchemy · SQLite · Docker Compose

[Why TestDataFlow](#why-testdataflow) · [Features](#features) · [Screenshots](#screenshots) · [Quick Start](#quick-start) · [Automation Integration](#automation-integration) · [Comparison](#how-it-compares) · [API Documentation](#api-documentation) · [Contributing](#contributing)

</div>

---

## Introduction

TestDataFlow is a **lightweight, self-hosted test data center** for QA teams and independent developers. It combines projects, a case repository, manual test runs, JUnit/JSON execution results, pass-rate analysis, and API key management in one focused web application.

- Manual testers can maintain cases with preconditions, steps, and expected results, then filter them by module, tag, and execution type.
- Automated suites and CI pipelines can import JUnit XML or write JSON results through a REST API without setting up case mappings first.
- It uses **SQLite** by default: one Python process and one Docker Compose file are enough to get started, with no Elasticsearch, message queue, or other external middleware required.

> If you want a test case and result center that can be deployed quickly on an intranet or CI host, rather than a heavy platform that needs dedicated operations, TestDataFlow is built for that use case.

![TestDataFlow project overview: case statistics, recent test runs, and recently updated cases](assets/screenshots/en/project-overview.png)

## Why TestDataFlow

| What you care about | How TestDataFlow helps |
| --- | --- |
| **Low deployment cost** | One FastAPI app + SQLite + Docker Compose with no external service dependencies by default; suitable for intranets, offline environments, and small servers |
| **Manual and automated in one place** | Maintain steps and expected results in the case repository; JUnit XML / JSON results enter the same test-run and reporting views |
| **Readable results** | Pass rates exclude skipped results; failure messages, stack traces, standard output/error, JUnit properties, and Allure report links are preserved |
| **CI integration** | REST API, Swagger UI, ReDoc, and API keys with `read` / `write` scopes for pytest, Jenkins, GitHub Actions, and custom tools |
| **Repeatable execution data** | Idempotent updates by result identity and iteration within a run; supports repeated imports, appended reports, and manual case selection |
| **Account security** | Session authentication, profile editing and password changes, session revocation after password changes, API key copy and revocation, and product version display |
| **Team experience** | Persistent Simplified Chinese / English switching, responsive desktop and mobile layouts, with localized pages, dialogs, validation, and notifications |
| **Maintainable codebase** | Python 3.12+, FastAPI, SQLAlchemy, Jinja2, and Pydantic in a clear structure with regression tests |

```mermaid
flowchart LR
    U["Projects and module-based case repository"] --> R["Manual test runs"]
    T["pytest / Playwright / Jenkins"] --> J["JUnit XML / JSON"]
    J --> API["TestDataFlow REST API"]
    API --> E["Test runs and execution results"]
    R --> E
    E --> D["Pass rate / failure details / logs / Allure report links"]
```

## Features

| Capability | Description |
| --- | --- |
| Project workspace | Create, edit, and delete projects; view total cases, automated/manual breakdowns, run counts, and recent runs |
| Module-based repository | Organize cases in a collapsible module hierarchy; add or delete modules and combine module, tag, execution-type, and keyword filters |
| Case editing | Edit cases in a right-side drawer with preconditions, steps, expected results, priorities, and tags; receive a warning before discarding unsaved changes |
| Execution types | Manage manual and automated cases independently of ordinary tags |
| Manual test runs | Select all project cases by default, or search and select a subset; runs retain a snapshot of the selected case IDs |
| Automated result ingestion | Upload one or more JUnit XML files, or submit JSON results in bulk through the API |
| Idempotent updates | Update matching results within a run by identity and iteration; support repeated imports and appending results |
| Result analysis | Review passed, failed, error, and skipped counts, duration, breakdown by class, status filters, and keyword search |
| Execution evidence | Preserve failure messages, stack traces, standard output/error, JUnit properties, and links to Allure reports |
| Access management | User login, session authentication, and API keys with `read` / `write` scopes, copy, and revocation |
| Profile and security | Update display name, email, and password; password changes revoke existing login sessions; product version appears on the login page and workspace |
| Bilingual and responsive | Persistent Simplified Chinese / English switching on the login page and workspace; desktop and mobile layouts |
| AI agent integration | Built-in read-only MCP server (`tdf-mcp`) exposing failed results, logs, matched cases, and quality trends to AI clients |
| Deployment and operations | Docker Compose, persistent data volumes, a health endpoint, and administrator CLI commands |

### Statistics and Behavior

- **Total cases = automated cases + manual cases**.
- **Pass rate = passed ÷ (total results − skipped) × 100%**. Failed results and errors remain in the denominator.
- Runs with no results, or only skipped results, display `0%` rather than being treated as fully passed.
- Deleting a module and its submodules preserves their cases and moves them to **Unassigned**.

## Screenshots

> These screenshots come from an isolated local demo environment. All projects, cases, and execution results are fictional; no real business data or complete API keys are shown. Click an image to view it at full size. Chinese interface screenshots are available in the [Chinese README](README.md#界面预览).

<details>
<summary><strong>Project workspace</strong> · Multiple projects and case statistics</summary>

Keep products in separate projects and quickly assess the size of each case repository and its execution history.

![Project workspace: project cards with manual and automated case counts](assets/screenshots/en/projects.png)

</details>

<details>
<summary><strong>Module-based case repository</strong> · Hierarchical modules and combined filters</summary>

Organize cases by business module and filter by keyword, tag, and execution type. Expand or collapse module branches as needed.

![Case repository: collapsible module tree, tags, and execution-type filters](assets/screenshots/en/case-library.png)

</details>

<details>
<summary><strong>Case editor drawer</strong> · Steps and expected results</summary>

Edit cases in a right-side drawer without losing the list context. Maintain preconditions and add, reorder, or remove execution steps.

![Case editor drawer: preconditions, actions, and expected results](assets/screenshots/en/case-editor.png)

</details>

<details>
<summary><strong>Manual run creation</strong> · Select all cases or search for a subset</summary>

Choose the test scope directly from the project repository instead of adding cases one at a time.

![New test run: case search, select-all control, and selection count](assets/screenshots/en/manual-run.png)

</details>

<details>
<summary><strong>Test run list</strong> · Execution status, pass rates, and pagination</summary>

Review historical result distributions. Pass rates exclude skipped results, and the list displays five runs per page by default.

![Test run list: status counts, pass rates, and page-size selection](assets/screenshots/en/test-runs.png)

</details>

<details>
<summary><strong>Execution result details</strong> · Status filters and failure investigation</summary>

Inspect result counts, duration, failure messages, and breakdowns by class. Locate results by status or keyword.

![Run details: result statistics, failure information, metadata, and breakdown by class](assets/screenshots/en/run-detail.png)

</details>

<details>
<summary><strong>API key management</strong> · Scopes, copying, and revocation</summary>

Assign separate keys to Jenkins, automation scripts, and reporting services. The list displays only prefixes; copying a complete key requires an explicit action.

![API key management: scopes, last-used timestamps, copy controls, and revocation](assets/screenshots/en/api-keys.png)

</details>

## Quick Start

### Option 1: Prebuilt Docker Image (fastest)

Docker Engine is required. Images are published to GitHub Container Registry:

```bash
git clone https://github.com/jialiangbao/testdataflow.git
cd testdataflow
cp .env.example .env
# Edit .env and set at least TDF_SECRET_KEY and TDF_ADMIN_PASSWORD

docker run -d --name testdataflow \
  --restart unless-stopped \
  --env-file .env \
  -p 8000:8000 \
  -e TDF_DATABASE_URL=sqlite:////app/data/testdataflow.db \
  -e TDF_HOST=0.0.0.0 \
  -e TDF_PORT=8000 \
  -v tdf_data:/app/data \
  ghcr.io/jialiangbao/testdataflow:0.1.0
```

Open **http://127.0.0.1:8000** and sign in with the administrator credentials configured in `.env`.

> You can also run `docker pull ghcr.io/jialiangbao/testdataflow:0.1.0` separately. When upgrading, change the image tag and keep the `tdf_data` volume.

### Option 2: Docker Compose from Source

Docker Engine and Docker Compose are required.

```bash
git clone https://github.com/jialiangbao/testdataflow.git
cd testdataflow
cp .env.example .env
```

Before starting, edit `.env` and change at least the following settings:

```dotenv
TDF_SECRET_KEY=replace-with-a-long-random-secret
TDF_ADMIN_USERNAME=admin
TDF_ADMIN_PASSWORD=replace-with-a-strong-password
```

Generate a random secret with one of these commands, then save it as `TDF_SECRET_KEY`:

```bash
# macOS / Linux
openssl rand -hex 32

# Or with Python
python -c "import secrets; print(secrets.token_urlsafe(48))"
```

Start the service:

```bash
docker compose up -d --build

# Check service status
docker compose ps

# Check service health
curl --fail http://127.0.0.1:8000/health
```

Open **http://127.0.0.1:8000** and sign in with the administrator credentials configured in `.env`.

> The default passwords in `.env.example` are for local evaluation only. Replace `TDF_SECRET_KEY` and the administrator password before exposing the service to a shared network or the internet. On Windows, use `Copy-Item .env.example .env` instead of `cp`.

### Option 3: Run Locally

Requirements: Python **3.12 or later**, [uv](https://docs.astral.sh/uv/), and Git.

```bash
cp .env.example .env
# Edit .env and set at least TDF_SECRET_KEY and TDF_ADMIN_PASSWORD
uv sync --locked
uv run tdf run
```

Open **http://127.0.0.1:8000** and sign in with the administrator credentials configured in `.env`.

> The administrator is created automatically only when the users table is empty. Once users exist, changing environment variables does not reset their passwords.

### First Steps

1. **Create a project** to separate data by product or testing scope.
2. **Create modules** to organize manual and automated cases by business area.
3. **Maintain cases** with execution types, steps, and expected results.
4. **Create a run or import a report**. Manual runs let you choose cases; automated runs can receive results directly.
5. **Review results** using status filters, failure information, logs, and report links.

### Interface Language

Switch between **简体中文 / English** in the top-right corner of the login page or at the bottom of the workspace sidebar. The first visit follows the browser language, with Chinese as the fallback for unsupported languages. A manual selection is saved in a cookie for one year and persists across refreshes, sign-ins, and sign-outs. Switching preserves the current page and filter parameters; it does not translate or modify project names, case content, tags, or execution logs.

API status values, permission scopes, and existing error `detail` fields remain unchanged. Error responses also include a `message` localized to the interface language. English catalogs live in `src/testdataflow/locales/en/` and are shared by server-rendered templates and frontend scripts.

## Deployment and Operations

### Updates, Logs, and Persistence

```bash
# Rebuild after updating the source code
docker compose up -d --build

# Follow logs
docker compose logs -f testdataflow

# Check service status
docker compose ps
```

Compose mounts the named volume `tdf_data` at `/app/data`. The SQLite database is stored at `/app/data/testdataflow.db`. Docker normally prefixes the volume name with the Compose project name.

- Rebuilding or replacing the container does not delete the named volume.
- **Do not run `docker compose down -v` unless you intend to delete persistent data.**
- Back up the database and deployment configuration before upgrading. For a live SQLite database, use the SQLite backup API, or stop the service before copying the database file.
- In restricted networks, set `PYTHON_IMAGE` and `PIP_INDEX_URL` in `.env` to use accessible mirrors.

### Deployment Security

- Use an HTTPS reverse proxy when exposing the service, and restrict unnecessary network access.
- After enabling HTTPS, set `TDF_COOKIE_SECURE=true`.
- Never commit `.env`, databases, backups, or real API keys.
- **Do not change `TDF_SECRET_KEY` casually**: changing it invalidates existing sessions and makes previously encrypted key copies unreadable. API key hash authentication continues to work.
- API key scopes do not provide project-level isolation. The current implementation should not be treated as a multi-tenant access control system.
- Back up persistent data and essential configuration before modifications or upgrades.

## Automation Integration

One of the design goals of TestDataFlow is to bring manual cases and automated CI results into the same data model without forcing you to maintain a complete case mapping first.

### 1. Prepare an API Key

Sign in to the web interface and create a key under **API Keys**, selecting the `read` / `write` scopes you need. New keys are saved automatically and can be copied from the list. Revoke them when they are no longer needed.

New keys have an encrypted copy for signed-in users to retrieve; authentication still uses hash verification. Legacy keys stored only as hashes remain valid for authentication but cannot be recovered. Create a replacement if you need a copyable key.

Set these variables in your local environment or CI credential configuration:

```bash
export TDF_URL="http://127.0.0.1:8000"
export TDF_TOKEN="<your-api-key>"
```

> Never put real keys in source code or commit them to the repository. The examples below assume project ID `1`; replace it with your actual project ID.

### 2. Generate and Import a JUnit Report

Using pytest as an example:

```bash
python -m pytest --junitxml=test-results/junit.xml

curl --fail-with-body \
  "$TDF_URL/api/v1/projects/1/runs/import" \
  -H "Authorization: Bearer $TDF_TOKEN" \
  --form-string "name=nightly-main" \
  --form "files=@test-results/junit.xml;type=application/xml"
```

You can also append results to an existing run:

```bash
curl --fail-with-body \
  "$TDF_URL/api/v1/projects/1/runs/import" \
  -H "Authorization: Bearer $TDF_TOKEN" \
  --form-string "run_id=3" \
  --form "files=@test-results/junit.xml;type=application/xml"
```

If a run with the same name already exists, its results are updated. The response includes the run ID, added and updated result counts, and a summary. Repeat the `files` field to import multiple reports.

In Jenkins, store the key as a credential and inject it as an environment variable. Call the same endpoint in a post-test pipeline step, and ensure report upload runs even when tests fail.

#### GitHub Actions Upload Example

```yaml
- name: Run tests
  run: python -m pytest --junitxml=test-results/junit.xml

- name: Upload report to TestDataFlow
  if: always()
  run: |
    curl --fail-with-body \
      "${{ secrets.TDF_URL }}/api/v1/projects/1/runs/import" \
      -H "Authorization: Bearer ${{ secrets.TDF_TOKEN }}" \
      --form-string "name=${GITHUB_WORKFLOW}-${GITHUB_RUN_ID}" \
      --form "files=@test-results/junit.xml;type=application/xml"
```

### 3. Write JSON Results Directly

Useful for custom test frameworks and internal task platforms:

```bash
curl --fail-with-body \
  "$TDF_URL/api/v1/runs/3/results" \
  -H "Authorization: Bearer $TDF_TOKEN" \
  -H "Content-Type: application/json" \
  --data '[
    {
      "name": "test_login",
      "node_id": "tests::test_login",
      "status": "passed",
      "duration_ms": 1200
    },
    {
      "name": "test_checkout",
      "node_id": "tests::test_checkout",
      "status": "failed",
      "message": "Expected total to equal 100"
    }
  ]'
```

### 4. Optionally Synchronize the Case Repository

Automated results can be imported directly. If you also want to maintain test descriptions in the repository, create or update cases in bulk by `identifier`:

```bash
curl --fail-with-body \
  "$TDF_URL/api/v1/projects/1/cases/bulk" \
  -H "Authorization: Bearer $TDF_TOKEN" \
  -H "Content-Type: application/json" \
  --data '{
    "cases": [
      {
        "identifier": "events::test_total_events",
        "name": "Verify the total event count",
        "class_name": "EventsTest",
        "folder": "Operations/Events",
        "automated": true,
        "tags": ["smoke"],
        "steps": [
          {"order": 1, "action": "Open the events page", "expected": "The event list is displayed"},
          {"order": 2, "action": "Check the total event count", "expected": "The count matches the query results"}
        ]
      }
    ]
  }'
```

The API fields `folder` / `folder_id` correspond to the **Module** field in the interface.

### Result Identity

Within a run, results are updated by `(result_key, iteration)`:

1. Use the `pytest_nodeid` JUnit property when present.
2. Otherwise, use `classname::name`.
3. `iteration` distinguishes iterations of the same result and defaults to `0`.

### Companion Automation Example

The [autotest-testdataflow](https://github.com/jialiangbao/autotest-testdataflow) repository provides a complete end-to-end example:

- Independent pytest + Playwright cases and page objects
- Dynamic case selection and execution in Jenkins
- Automatic case synchronization to TestDataFlow
- JUnit upload and browsable Allure reports in Jenkins
- Versioned and timestamped test run names

## MCP Server (AI Agent Integration)

The repository includes a zero-dependency, read-only MCP server (`tdf-mcp`) so MCP-capable AI clients such as Claude Code, Claude Desktop, and Cursor can read TestDataFlow runs, failure logs, and cases for failure triage, test-fix suggestions, and quality trend analysis.

- `get_failure_context` returns a run summary, failed/error results, tracebacks, stdout/stderr, and matching cases in one call
- `get_quality_trend` returns chronological pass-rate changes; `get_failure_trends` finds tests that fail repeatedly across runs
- Read-only: only an API key with the `read` scope is needed; no test data is modified
- Uses only the Python standard library for stdio JSON-RPC, with no extra packages to install

Quick start:

```bash
export TDF_BASE_URL="http://127.0.0.1:8000"
export TDF_API_KEY="<your-read-api-key>"
uv run --project /path/to/testdataflow tdf-mcp
```

Connect Claude Code:

```bash
claude mcp add testdataflow \
  -e TDF_BASE_URL=http://127.0.0.1:8000 \
  -e TDF_API_KEY=<your-read-api-key> \
  -- uv run --project /path/to/testdataflow tdf-mcp
```

Then ask the AI to “analyze the latest failed run for project 1 and suggest fixes using the case repository” or “analyze pass rates and recurring failures across the last 10 runs.” See [docs/mcp.en.md](docs/mcp.en.md) for the full tool list, Claude Desktop configuration, and security boundaries.

## How It Compares

TestDataFlow does not try to replace every heavy test platform. It focuses on one practical entry point: **lightweight self-hosting + cases and results in one place + fast CI integration**.

| Project | Focus | Deployment and usage characteristics |
| --- | --- | --- |
| **TestDataFlow** | Lightweight test data center | One Python app + SQLite; manual case repository, JUnit/JSON results, API keys, bilingual responsive UI, started with one Docker Compose command |
| [Allure Report](https://github.com/allure-framework/allure2) | Test report visualization | Strong report presentation and mature ecosystem; usually paired with framework adapters and not a complete case repository or project management platform |
| [ReportPortal](https://github.com/reportportal/reportportal) | Automated test reporting and analytics | Complete feature set for larger teams; typically requires a multi-service stack and dedicated operations |
| [Kiwi TCMS](https://github.com/kiwitcms/Kiwi) | Open source test case management | Mature test planning, case, and workflow management; closer to a full test management system |
| [TestLink](https://github.com/TestLinkOpenSourceTRMS/testlink-code) | Classic test and requirements management | Broad feature coverage for teams with established test management processes |

### Suitable For

- Small teams or independent developers who want a self-hosted test case and result center
- Intranets, offline environments, or restricted networks where a multi-component test platform is too heavy
- Teams with both manual cases and pytest/Jenkins/custom CI automation results
- Quickly reviewing pass rates, failure details, execution logs, and Allure report links
- Teaching, demos, outsourced delivery, or internal tool prototypes

### Not Aimed At

- Complex multi-tenant isolation, fine-grained project permissions, and full audit compliance
- Very large-scale concurrent analytics and long-term data warehousing
- Full ALM workflows covering requirements, defects, iterations, and releases

## API Documentation

After starting the service, the following endpoints are available:

| Interface | Path |
| --- | --- |
| Swagger UI | `/docs` |
| ReDoc | `/redoc` |
| OpenAPI Schema | `/openapi.json` |
| Health check | `/health` |

Business endpoints use the `/api/v1` prefix. The web interface authenticates with session cookies; scripts authenticate with `Authorization: Bearer <key>`.

<details>
<summary><strong>Common endpoints</strong></summary>

| Method | Path (without `/api/v1`) | Purpose |
| --- | --- | --- |
| `POST` | `/auth/login`, `/auth/logout` | Sign in and sign out |
| `GET` | `/auth/me` | Get the current user and permissions |
| `PATCH` | `/auth/me` | Update display name and email |
| `POST` | `/auth/password` | Change the current password and revoke old sessions |
| `GET` / `POST` | `/tokens` | List or create API keys |
| `GET` | `/tokens/{id}/secret` | Retrieve a copyable key after login; session authentication only |
| `DELETE` | `/tokens/{id}` | Revoke an API key |
| `GET` / `POST` | `/projects` | List or create projects |
| `GET` / `PATCH` / `DELETE` | `/projects/{id}` | Get, update, or delete a project |
| `GET` / `POST` | `/projects/{id}/folders` | List or create modules |
| `DELETE` | `/projects/{id}/folders/{folder_id}` | Delete a module while preserving its cases |
| `GET` / `POST` | `/projects/{id}/cases` | Filter or create cases |
| `POST` | `/projects/{id}/cases/bulk` | Synchronize cases in bulk |
| `GET` / `PATCH` / `DELETE` | `/cases/{id}` | Get, update, or delete a case |
| `GET` / `POST` | `/projects/{id}/runs` | List or create runs |
| `GET` / `PATCH` / `DELETE` | `/runs/{id}` | Get, update, or delete a run |
| `POST` | `/projects/{id}/runs/import` | Import JUnit reports |
| `GET` / `POST` | `/runs/{id}/results` | List results or write them in bulk |
| `GET` | `/runs/{id}/summary` | Get a run summary |
| `POST` | `/runs/{id}/complete` | Mark a run as completed |

</details>

## Configuration

Start with `.env.example`:

| Variable | Example | Description |
| --- | --- | --- |
| `TDF_DATABASE_URL` | `sqlite:///./data/testdataflow.db` | Local database URL; Compose uses SQLite inside the mounted volume |
| `TDF_SECRET_KEY` | **Replace with a long random secret** | Signs sessions and encrypts API keys; keep it secure and stable after deployment |
| `TDF_ADMIN_USERNAME` | `admin` | Administrator username created on the first startup |
| `TDF_ADMIN_PASSWORD` | **Set a strong password** | Administrator password used on the first startup |
| `TDF_SESSION_COOKIE` | `tdf_session` | Session cookie name |
| `TDF_SESSION_TTL_SECONDS` | `604800` | Session lifetime in seconds |
| `TDF_COOKIE_SECURE` | `false` | Set to `true` for HTTPS deployments |
| `TDF_HOST` / `TDF_PORT` | `127.0.0.1` / `8000` | Local bind address and port |
| `TDF_PUBLISH_PORT` | `8000` | Published port for Compose |
| `PYTHON_IMAGE` | `python:3.12-slim` | Base image for Docker builds |
| `PIP_INDEX_URL` | `https://pypi.org/simple` | Python package index used during Docker builds |

### Administrator Commands

```bash
# Create a user; replace the example password with a real strong password
uv run tdf create-user alice '<strong-password>' --role member --display-name Alice

# Reset an existing user's password
uv run tdf reset-password admin '<new-strong-password>'
```

Passwords are positional arguments in these commands. Avoid shared terminals, and be aware that shell history and process arguments may expose them.

## Development and Testing

```bash
uv sync --locked
uv run tdf run --reload
```

Run the regression tests:

```bash
uv run pytest -q
```

### Project Structure

```text
.
├── src/testdataflow/
│   ├── api/          # Authentication, keys, projects, cases, and runs
│   ├── services/     # Case management, result ingestion, and statistics
│   ├── templates/    # Jinja2 page templates
│   ├── static/       # Styles and frontend interactions
│   ├── locales/en/   # Shared English translation catalogs
│   ├── i18n.py       # Language selection and message translation
│   ├── models.py     # Data models
│   ├── junit.py      # JUnit XML parsing
│   ├── security.py   # Password, session, and API key handling
│   ├── web.py        # Page routes
│   ├── mcp_server.py # Read-only MCP server for AI agents
│   └── cli.py        # CLI entry point
├── tests/            # Regression tests
├── assets/           # README demo screenshots
├── docker-compose.yml
├── Dockerfile
├── pyproject.toml
└── .env.example
```

## Roadmap

The current version is `0.1.0`. The following directions come from practical usage needs; feedback and votes are welcome in Issues:

- Add GitHub Actions and GitLab CI starter templates
- CSV import and export for cases and results
- Optional Allure report attachment archiving and aggregation
- PostgreSQL deployment, backup, and recovery guidance
- Finer-grained project permissions and audit logs

## License

This project is licensed under the [Apache License 2.0](LICENSE). You may use, modify, distribute, and commercialize it, including in closed-source integrations, provided you retain the license and copyright notices.

## Contributing

TestDataFlow is still at an early stage, and contributions of all kinds are welcome:

- **Star**: if this project helps you, a Star makes it easier for more testers and QA teams to discover it.
- **Try it and share feedback**: follow the quick start and report problems, use cases, or documentation gaps in [Issues](https://github.com/jialiangbao/testdataflow/issues).
- **Fork and open a PR**: bug fixes, CI integration examples, Chinese/English documentation improvements, and new tests are all welcome. [Open a Pull Request](https://github.com/jialiangbao/testdataflow/pulls).
- **Share it**: recommend the project to teams looking for a lightweight test management or CI result summary tool.

Before submitting code, read [CONTRIBUTING.md](CONTRIBUTING.md) and run `uv run pytest -q`, and make sure your changes contain no real credentials, databases, or business test data. Please follow the [Code of Conduct](CODE_OF_CONDUCT.md) when participating, and report security issues privately according to [SECURITY.md](SECURITY.md).
