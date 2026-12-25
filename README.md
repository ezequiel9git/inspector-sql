# Inspector SQL

A lightweight SQL analysis tool for developers.

[Español](README.es.md)

## About

Inspector SQL is an open-source web application designed
to analyze, format, compare and visualize SQL queries
without connecting to a database.

Oracle SQL is the primary supported dialect, with
additional support for other SQL dialects.

## Features

- SQL structural analysis.
- SQL formatting.
- Query comparison.
- Best-practice warnings.
- Interactive table relationship diagrams.
- JasperReports parameter support.
- Light, dark and automatic themes.
- Spanish and English interface.

## Technology stack

- Python
- Flask
- SQLGlot
- HTML
- CSS
- JavaScript
- Pytest
- Ruff

## Privacy

SQL queries are not executed or stored.

The application is designed to perform static analysis
without database credentials or database connections.

The language selector supports Spanish (ES) and English (EN). A preference cookie remembers only the selected language; the theme is remembered in local storage. Neither stores SQL. Changing the language reloads the current tool, with confirmation when there are edits or results.

## Project status

Under active development.

## License

MIT (planned).
