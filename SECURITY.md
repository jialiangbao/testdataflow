# Security Policy

## Supported versions

Security fixes are provided for the latest released version of TestDataFlow.

| Version | Supported |
| --- | --- |
| 0.1.x | Yes |
| Earlier versions | No |

## Reporting a vulnerability

Please do **not** open a public issue for security vulnerabilities.

Report suspected vulnerabilities privately through [GitHub Security Advisories](https://github.com/jialiangbao/testdataflow/security/advisories/new). Include:

- affected version (from `/health`) and deployment method
- a clear description of the impact
- reproduction steps or a proof of concept
- any relevant logs or configuration with secrets removed

Never include real API keys, passwords, session cookies, `.env` files, or production database contents in a report. Maintainers will acknowledge reports on a best-effort basis and coordinate disclosure after a fix is available.

## Deployment notes

- Replace `TDF_SECRET_KEY` and the bootstrap administrator password before exposing the service.
- Use HTTPS and set `TDF_COOKIE_SECURE=true` for non-local deployments.
- Do not expose the SQLite database file or `.env` through a web server.
- API key scopes are not a multi-tenant project permission system; do not treat this project as a full access-control platform.
- Back up persistent data before upgrades and keep secrets outside source control.
