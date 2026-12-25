# Inspector SQL

**Comprende consultas SQL complejas antes de ejecutarlas.**

[English](README.md) · [Instalación](#puesta-en-marcha) · [Arquitectura](docs/arquitectura.md) · [Historial](CHANGELOG.md)

Inspector SQL es una aplicación web ligera y local para desarrolladores que trabajan con SQL. Permite inspeccionar la estructura de las consultas, formatearlas, comparar cambios y visualizar relaciones sin conexión a una base de datos, cuentas de usuario ni historial de consultas.

Diseñado especialmente para **Oracle SQL** y flujos de trabajo con informes, también admite PostgreSQL, MySQL, SQL Server y SQLite.

![Analizador de Inspector SQL en modo oscuro con una consulta y sus métricas estructurales](docs/capturas/analizador.jpg)

## Funcionalidades

| Herramienta | Qué permite hacer |
| --- | --- |
| **Analizador SQL** | Inspeccionar tablas, columnas, alias, uniones, CTE, funciones y parámetros. Incluye un árbol sintáctico abstracto (AST) desplegable. |
| **Formateador** | Ajustar indentación, caja de palabras reservadas y listas; comprueba la coherencia de tokens y AST antes de devolver el resultado. |
| **Comparador** | Ver las diferencias textuales y estructurales entre dos consultas del mismo dialecto. |
| **Advertencias** | Detectar patrones que merece la pena revisar y explicar por qué, sin afirmar que mide el rendimiento de la base de datos. |
| **Relaciones** | Visualizar un diagrama interactivo de fuentes, uniones y condiciones, organizado por ámbitos de consulta. |
| **JasperReports** | Inventariar expresiones como `$P{...}`, `$P!{...}` y `$X{...}`; inspeccionar una representación simbólica de SQL cuando es posible. |

El editor incluye resaltado de sintaxis, sugerencias de palabras reservadas según el dialecto, números de línea y localización de errores sintácticos cuando está disponible. La interfaz ofrece temas claro, oscuro y automático, español e inglés, atajos de teclado y diseño adaptable.

![Diagrama interactivo de relaciones SQL en modo claro](docs/capturas/relaciones.jpg)

[Ver el inspector de parámetros JasperReports](docs/capturas/jasperreports.jpg).

## Puesta en marcha

Requisitos: **Python 3.12** y Git. No hace falta instalar una base de datos, Docker o Node.js ni registrar usuarios.

En Ubuntu (u otra distribución Linux con Python y `venv` instalados):

```bash
git clone https://github.com/ezequiel9git/inspector-sql.git
cd inspector-sql
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python ejecutar.py
```

Si Ubuntu indica que `ensurepip` no está disponible, instala primero el paquete `python3.12-venv` (`sudo apt install python3.12-venv`) y vuelve a crear el entorno virtual.

Abre **http://127.0.0.1:5000**. Selecciona la herramienta y el dialecto, carga el ejemplo integrado o pega una consulta SELECT y pulsa el botón principal.

Para detener el servidor, pulsa `Ctrl+C`. La próxima vez, activa `.venv` y lanza de nuevo `python ejecutar.py`.

## Arquitectura

```text
Navegador (HTML, CSS, JavaScript, CodeMirror)
        │ JSON sobre HTTP
        ▼
Rutas Flask / validación de entradas
        │
        ▼
Servicios de análisis independientes
        │
        ▼
SQLGlot — tokens, árboles sintácticos y ámbitos
```

El backend Python está separado de la presentación y la interacción. Los servicios trabajan sobre texto SQL y árboles sintácticos; no existe una capa de base de datos. El editor ya compilado y las licencias de sus componentes se incluyen en el repositorio.

- **Backend:** Python 3.12, Flask y SQLGlot.
- **Frontend:** HTML, CSS, JavaScript, Jinja y CodeMirror.
- **Calidad:** Pytest, Ruff y dependencias fijadas para un desarrollo reproducible.

Consulta las [notas de arquitectura y API](docs/arquitectura.md) para conocer las responsabilidades, límites y ejemplos de peticiones.

## Desarrollo y pruebas

Desde el entorno virtual activado:

```bash
python -m pip install -r requirements-lock.txt
python -m pytest
ruff check .
ruff format --check .
python -m pip check
```

El archivo lock incluye las dependencias de ejecución y desarrollo. Las pruebas automatizadas cubren la API, dialectos SQL, análisis estructural, herramientas de edición, parámetros, internacionalización, temas y casos de regresión.

Node.js y npm solo son necesarios para modificar y recompilar el editor. Consulta las [instrucciones de compilación](herramientas/editor-sql/README.md).

## Privacidad y limitaciones

- El SQL se procesa localmente en memoria y la aplicación no lo ejecuta ni guarda. No se requieren credenciales ni conexiones a bases de datos.
- La cookie del idioma y la preferencia local del tema solo contienen opciones visuales. La aplicación no escribe intencionadamente SQL en el almacenamiento del navegador. La API utiliza `Cache-Control: no-store`. El portapapeles, los archivos descargados, las extensiones y los servicios del sistema operativo quedan fuera del control de la aplicación.
- El servidor predeterminado escucha en la dirección de bucle local, admite únicamente `localhost` y `127.0.0.1` como hosts y no activa el modo de depuración. Es una herramienta de desarrollo local, no un servicio público preparado para producción.
- SQLGlot proporciona análisis estático, no validación de ejecución específica de una base de datos. No verifica la existencia de tablas ni columnas, permisos o coste de ejecución.
- La comparación no demuestra equivalencia semántica, las advertencias son heurísticas y los diagramas se deducen de la consulta, no de un catálogo.
- Las expresiones dinámicas de JasperReports no siempre pueden resolverse sin valores de parámetros. El SQL no admitido o incompleto se notifica en lugar de ejecutarse.

## Estado y licencia

**Versión 1.0.0 — primera versión estable para uso local.** Consulta el [historial de cambios](CHANGELOG.md). El código propio se distribuye bajo la [licencia MIT](LICENSE). Los componentes externos del editor conservan sus [respectivas licencias](aplicacion/static/vendor/LICENCIAS-editor.txt).
