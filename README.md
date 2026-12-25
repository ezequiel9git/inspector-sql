# Inspector SQL

**Understand complex SQL queries before you run them.**

[Español](README.es.md) · [Installation](#getting-started) · [Architecture](docs/arquitectura.md) · [Changelog](CHANGELOG.md)

Inspector SQL is a lightweight, local web application for developers who work with SQL. It inspects query structure, formats SQL, compares changes and visualizes relationships — without a database connection, an account or a query history.

Designed with **Oracle SQL** and reporting workflows in mind, it also supports PostgreSQL, MySQL, SQL Server and SQLite.

![Inspector SQL analyzer in dark mode, displaying a highlighted query and its structural metrics](docs/capturas/analizador.jpg)

## Features

| Tool | What it does |
| --- | --- |
| **SQL Analyzer** | Inspects tables, columns, aliases, joins, CTEs, functions and parameters. Includes an expandable abstract syntax tree (AST). |
| **SQL Formatter** | Changes indentation, keyword casing and list layout; checks token and AST consistency before returning the result. |
| **SQL Comparator** | Shows textual and structural differences between two queries using the same dialect. |
| **SQL Warnings** | Highlights patterns worth reviewing and explains why, without claiming to measure database performance. |
| **SQL Relationships** | Displays an interactive diagram of query sources, joins and conditions, organized by query scope. |
| **JasperReports** | Inventories parameter expressions such as `$P{...}`, `$P!{...}` and `$X{...}`; inspects a symbolic SQL representation when possible. |

The editor includes syntax highlighting, dialect-aware keyword suggestions, line numbers and syntax-error positioning where available. The interface supports light, dark and automatic themes, Spanish and English, keyboard shortcuts and responsive layouts.

![Interactive SQL relationship diagram in light mode](docs/capturas/relaciones.jpg)

[See the JasperReports parameter inspector](docs/capturas/jasperreports.jpg).

## Getting started

Requirements: **Python 3.12** and Git. No database server, Docker, Node.js or user registration is required to run the application.

On Ubuntu (or another Linux distribution with Python and `venv` installed):

```bash
git clone https://github.com/ezequiel9git/inspector-sql.git
cd inspector-sql
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python ejecutar.py
```

If Ubuntu reports that `ensurepip` is unavailable, install the `python3.12-venv` package first (`sudo apt install python3.12-venv`), then recreate the virtual environment.

Open **http://127.0.0.1:5000**. Choose a tool and dialect, load the built-in example or paste one SELECT query, then click the primary action button.

To stop the server, press `Ctrl+C`. Next time, activate `.venv` and run `python ejecutar.py` again.

## Architecture

```text
Browser (HTML, CSS, JavaScript, CodeMirror)
        │ JSON over HTTP
        ▼
Flask routes / input validation
        │
        ▼
Independent analysis services
        │
        ▼
SQLGlot — tokens, syntax trees and scopes
```

The Python backend is separated from rendering and interaction. Services operate on SQL text and syntax trees; there is no database layer. The prebuilt editor bundle and its third-party licenses are shipped with the repository.

- **Backend:** Python 3.12, Flask, SQLGlot
- **Frontend:** HTML, CSS, JavaScript, Jinja and CodeMirror
- **Quality:** Pytest, Ruff and pinned dependencies for reproducible development

See [architecture and API notes](docs/arquitectura.md) (Spanish) for service responsibilities, limits and request/response examples.

## Development and testing

From the activated virtual environment:

```bash
python -m pip install -r requirements-lock.txt
python -m pytest
ruff check .
ruff format --check .
python -m pip check
```

The lock file includes both runtime and development dependencies. The automated test suite covers the API, SQL dialects, structural analysis, editing tools, parameter inspection, localization, themes and regression cases.

Node.js and npm are needed only to modify and rebuild the editor bundle. See the [editor build instructions](herramientas/editor-sql/README.md).

## Privacy and limitations

- SQL is processed locally in memory and is neither executed nor saved by the application. No database credentials or connection are needed.
- The language cookie and local theme preference contain only display choices. SQL is not intentionally written to browser storage. API responses use `Cache-Control: no-store`. Browser clipboard, downloaded files, extensions and operating-system services are outside the application's control.
- The default server listens on the loopback address, restricts accepted hosts to `localhost` and `127.0.0.1`, and does not enable debug mode. This is a local development tool, not a hardened public service.
- SQLGlot provides static parsing, not database-specific execution validation. The app does not verify that tables or columns exist, inspect permissions or estimate execution cost.
- Comparison does not prove semantic equivalence, warnings are heuristics, and relationship diagrams are inferred from the query rather than a database catalog.
- Dynamic JasperReports expressions cannot always be resolved without actual parameter values. Unsupported or incomplete SQL is reported rather than executed.

## Project status and license

**Version 1.0.0 — first stable release for local use.** See the [changelog](CHANGELOG.md) for highlights. The project's own code is distributed under the [MIT License](LICENSE). Third-party editor components retain their [respective licenses](aplicacion/static/vendor/LICENCIAS-editor.txt).
