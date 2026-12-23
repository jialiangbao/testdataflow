# Contributing to TestDataFlow

Thanks for considering a contribution! Issues, documentation improvements, integration examples, translations, and pull requests are all welcome.

## Ways to contribute

- **Star the project** if it is useful to you.
- **Report bugs** with the bug report issue template, including the version from `/health`, deployment method, and reproduction steps.
- **Request features** with a clear problem statement and your use case.
- **Improve documentation**: Chinese or English README, installation notes, screenshots, CI examples.
- **Submit code**: bug fixes, tests, API improvements, UI polish, or deployment templates.

Please do not include real credentials, tokens, `.env` files, databases, or business test data in issues, pull requests, or screenshots.

## Development setup

Requirements:

- Python 3.12+
- [uv](https://docs.astral.sh/uv/)
- Git

```bash
git clone https://github.com/jialiangbao/testdataflow.git
cd testdataflow
cp .env.example .env
# Edit .env and set at least TDF_SECRET_KEY and TDF_ADMIN_PASSWORD
uv sync --locked
uv run tdf run --reload
```

The application starts at **http://127.0.0.1:8000**.

## Running tests

```bash
uv run pytest -q
```

Please run the test suite before opening a pull request. For UI changes, also verify the affected flow in a browser on desktop and, where relevant, a mobile viewport.

## Pull request checklist

- Keep each pull request focused on one problem or feature.
- Add or update tests for behavior changes.
- Update `README.md`, `README.en.md`, or other documentation when user-facing behavior changes.
- Do not commit `.env`, databases, backups, API keys, or generated reports.
- Confirm the change includes no real customer or business data.
- Describe the motivation, approach, and verification steps in the pull request.

## Translations

English interface catalogs live in `src/testdataflow/locales/en/`. When adding or changing visible text, update both the Chinese source strings and the English catalog, and verify the affected page in both languages.

## License

By contributing, you agree that your contributions are licensed under the [Apache License 2.0](LICENSE).

By participating in this project, you agree to follow the [Code of Conduct](CODE_OF_CONDUCT.md). For security issues, follow [SECURITY.md](SECURITY.md) instead of opening a public issue.
