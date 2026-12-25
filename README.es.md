# Inspector SQL

Herramienta ligera de análisis SQL para desarrolladores.

[English](README.md)

## Acerca del proyecto

Inspector SQL es una aplicación web diseñada para
analizar, formatear, comparar y visualizar consultas SQL
sin necesidad de conectarse a una base de datos.

Oracle SQL es el dialecto prioritario, con soporte también
para PostgreSQL, MySQL, SQL Server y SQLite.

## Funcionalidades

- Análisis estructural de consultas SQL.
- Formateo de consultas.
- Comparación de consultas.
- Advertencias sobre buenas prácticas.
- Diagramas interactivos de relaciones entre tablas.
- Compatibilidad con parámetros de JasperReports.
- Temas claro, oscuro y automático.
- Interfaz en español e inglés.

## Tecnologías

- Python
- Flask
- SQLGlot
- HTML
- CSS
- JavaScript
- Pytest
- Ruff

## Privacidad

Las consultas SQL no se ejecutan ni se almacenan.

La aplicación está diseñada para realizar análisis
estático sin credenciales ni conexiones a bases de datos.

El selector de idioma admite español (ES) e inglés (EN). Una cookie recuerda exclusivamente el idioma seleccionado; el tema se recuerda en el almacenamiento local. Ninguno guarda SQL. Cambiar el idioma recarga la herramienta actual y solicita confirmación cuando hay ediciones o resultados.

## Estado del proyecto

En desarrollo activo.

## Licencia

MIT (prevista).
