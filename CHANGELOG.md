# Changelog

All notable changes to TestDataFlow are documented in this file.

## [Unreleased]

## [0.3.0] - 2026-12-29

### Added

- Project quality dashboard with product-version filtering, pass-rate trends, version summaries, recurring failure aggregation, and run detail tables
- Responsive quality dashboard layout with bilingual labels and accessible chart/table information

## [0.2.0] - 2026-12-29

### Added

- Read-only MCP server (`tdf-mcp`) for AI agents, with failure context (logs + matched cases), quality trends, recurring failure analysis, and case search
- Chinese and English MCP server documentation with Claude Code and Claude Desktop setup examples
- Import diagnostics for JUnit and JSON result batches, including identical-result deduplication and rejection of conflicting test identities

## [0.1.0] - 2026-12-23

### Added

- Project workspace with overview statistics, manual and automated case counts, recent runs, and pass rates
- Module-based test case repository with nested folders, tags, priorities, preconditions, steps, and expected results
- Manual test runs with selectable case subsets and persisted selection snapshots
- JUnit XML import and JSON result ingestion API with idempotent result updates
- Result analysis with status filtering, failure details, logs, JUnit properties, duration, and class breakdowns
- Session authentication, personal profile editing, password changes, session revocation, and product version display
- API keys with `read` and `write` scopes, copy and revocation workflows
- Simplified Chinese and English interface with persistent language selection and responsive layouts
- Docker Compose deployment, persistent SQLite volume, health endpoint, and administrator CLI commands
- Companion automation example in [autotest-testdataflow](https://github.com/jialiangbao/autotest-testdataflow)

### Documentation

- Chinese and English README editions with screenshots, architecture overview, CI integration examples, and comparison guidance
- Apache License 2.0
