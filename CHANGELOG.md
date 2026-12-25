# Changelog

Notable milestones in Inspector SQL. Version numbers follow the
major.minor.patch convention; the entries before 1.0.0 summarize the
development milestones rather than formal GitHub releases.

## 1.0.0 — First stable release

### Highlights

- Six tools in a single workspace: SQL Analyzer, Formatter, Comparator,
  Warnings, Relationships and JasperReports.
- Static SQL analysis for Oracle, PostgreSQL, MySQL, SQL Server and SQLite.
- Local SQL editor with syntax highlighting, keyword suggestions, line
  numbers and syntax-error positioning.
- Interactive AST and relationship visualizations.
- Bilingual Spanish/English interface and light, dark and automatic themes.
- No database connection, account, query history or remote dependencies at runtime.

### Release preparation

- Consistent version identifier in the application and status API.
- Fictional customers/orders example for inspecting JasperReports parameters.
- Updated screenshots and documentation for the first stable local release.
- Regression checks for all six page version labels and for the demo query.

## 0.13.0 — Robustness and documentation

- Bilingual HTTP error responses and input validation, including Unicode limits.
- Shared SELECT-only checks also reject write nodes and SELECT INTO.
- Local host restrictions, browser-protection headers and no-store API responses.
- Expanded Spanish and English README, architecture notes and screenshots.
- Regression tests for malformed requests, host restrictions and SQL edge cases.

## 0.12.0 and earlier — Development

- Created the Flask application and SQLGlot analysis services.
- Added structural analysis, query scopes, CTEs, columns, joins and AST.
- Built the SQL workspace and integrated a locally bundled CodeMirror editor.
- Added formatting, comparison, warnings, relationship diagrams and
  JasperReports parameter inspection.
- Introduced theme selection, localization and automated tests.

## Scope of the stable release

Version 1.0.0 is a local development tool. It does not execute SQL, validate
against a live database, prove query equivalence or provide execution plans.
See the [README](README.md) for limitations and installation instructions.
