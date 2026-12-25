# Arquitectura técnica de Inspector SQL

[Inicio (ES)](../README.es.md) · [Home (EN)](../README.md)

## 1. Organización del repositorio

| Ruta | Responsabilidad |
| --- | --- |
| `ejecutar.py` | Punto de entrada del servidor local. |
| `aplicacion/__init__.py` | Factoría Flask que configura la aplicación y registra rutas. |
| `aplicacion/configuracion.py` | Versión, dialectos, hosts y límites de entrada. |
| `aplicacion/rutas/` | Páginas HTML y API JSON. Valida la entrada y adapta los resultados. |
| `aplicacion/servicios/` | Lógica de análisis, formateo, comparación, advertencias, relaciones y JasperReports. |
| `aplicacion/templates/` | Plantillas Jinja, componentes y navegación compartida. |
| `aplicacion/static/` | Estilos, módulos JavaScript, editor compilado y licencias. |
| `aplicacion/idiomas/` | Catálogo de traducciones de presentación. |
| `herramientas/editor-sql/` | Fuente y herramientas opcionales para compilar el editor. |
| `pruebas/` | Pruebas automatizadas, principalmente del motor y de la API. |
| `laboratorio/` | Experimentos de exploración del parser SQL. |

## 2. Flujo de datos

1. El usuario escribe una consulta en el editor y selecciona su dialecto.
2. JavaScript envía una petición JSON a una ruta Flask del mismo origen.
3. La API comprueba el tipo de datos, dialecto, longitud y opciones.
4. Los servicios utilizan SQLGlot para interpretar una consulta de selección. La entrada común rechaza varias sentencias, sentencias ajenas a SELECT y nodos de escritura como DML, DDL o SELECT INTO. JasperReports tiene un tratamiento previo de parámetros y puede devolver inventario sin una representación SQL interpretable.
5. Cada servicio genera estructuras de datos independientes de HTML.
6. Flask devuelve JSON. JavaScript construye la interfaz con elementos del DOM, sin interpretar los fragmentos de consulta como HTML.

SQLGlot es el motor sintáctico, no una conexión a una base de datos. Los ámbitos (scopes) permiten distinguir las referencias a una CTE, una fuente derivada y una tabla externa sin consultar ningún catálogo.

### Decisiones de diseño

- **Flask y JavaScript sin framework frontend:** una aplicación ligera y fácil de instalar, sin un proceso de compilación general para el usuario final.
- **Editor compilado y versionado:** CodeMirror funciona con recursos locales; Node.js solo se necesita para cambiar el editor.
- **Servicios independientes:** se pueden probar directamente, sin levantar el servidor.
- **Formato conservador:** el formateador opera sobre tokens y comprueba la consistencia con el árbol original. El SQL regenerado de la pestaña SQL del analizador es otra representación, no la misma operación.
- **Comparación estructural:** distingue categorías de cambios sin prometer que dos consultas sean semánticamente equivalentes.
- **Interfaz bilingüe:** traduce etiquetas y diagnósticos; conserva identificadores, alias, literales SQL y claves JSON.

## 3. API local

La URL base de la ejecución predeterminada es `http://127.0.0.1:5000/api`.

| Método | Ruta | Entrada JSON |
| --- | --- | --- |
| GET | `/estado` | — |
| POST | `/analizar` | `consulta`, `dialecto` |
| POST | `/formatear` | `consulta`, `dialecto`, `opciones` (opcional) |
| POST | `/comparar` | `consulta_a`, `consulta_b`, `dialecto` |
| POST | `/advertencias` | `consulta`, `dialecto` |
| POST | `/relaciones` | `consulta`, `dialecto` |
| POST | `/jasperreports` | `consulta`, `dialecto` |

Los dialectos admitidos son `oracle`, `postgres`, `mysql`, `tsql` y `sqlite`. Si se omite, se utiliza Oracle. La cabecera opcional `X-Inspector-Idioma: en` solicita mensajes en inglés; por defecto se usan mensajes en español.

Ejemplo de análisis con datos ficticios:

```bash
curl -s -X POST http://127.0.0.1:5000/api/analizar \
  -H 'Content-Type: application/json' \
  -d '{"consulta":"SELECT d.nombre, COUNT(e.id) AS total FROM departamentos d LEFT JOIN empleados e ON e.id_departamento = d.id GROUP BY d.nombre","dialecto":"oracle"}'
```

Una respuesta satisfactoria contiene `correcto: true` y un objeto `resultado` específico de la herramienta. El analizador incluye `tipo`, `dialecto`, `tablas`, `columnas`, `metricas`, `consulta_formateada`, `ast` y `detalle`.

Una entrada inválida devuelve HTTP 400 y un objeto como:

```json
{
  "correcto": false,
  "error": "Introduce una consulta SQL."
}
```

Los errores sintácticos pueden incluir `ubicacion` (línea, columna final del token y longitud), mientras que los del comparador pueden indicar `consulta: "a"` o `"b"`. Los errores HTTP 404, 405, 413 y 500 de la API también devuelven JSON. El 405 conserva la cabecera `Allow`.

El formateador admite `opciones.indentacion` (2, 4 u 8), `opciones.palabras` (`mayusculas`, `minusculas` u `original`) y `opciones.columnas` (booleano).

## 4. Límites y privacidad

- El tamaño máximo de una consulta es 50 000 unidades UTF-16 (la unidad que usa el editor para su límite). El cuerpo HTTP admite hasta 1,5 MiB. Dos consultas del comparador están sujetas individualmente al límite.
- La visualización del AST tiene límites propios de 1 000 nodos y 40 niveles; el comparador, el grafo y las advertencias también acotan sus respectivas visualizaciones. El truncamiento no implica que la consulta esté incompleta.
- El formateador limita el resultado a 250 000 unidades UTF-16; la inspección de JasperReports limita el número de expresiones reconocidas a 500.
- Las respuestas de la API indican que no deben almacenarse en caché. Los recursos de la interfaz se sirven localmente; la política de contenidos permite scripts del mismo origen y estilos dinámicos necesarios para el editor y el grafo.
- El servidor está limitado por defecto a `127.0.0.1`, con depuración desactivada y validación de los hosts aceptados. No intenta ser una plataforma de producción multiusuario ni una barrera de seguridad para ejecutar SQL de terceros.
- No hay base de datos, telemetría ni almacenamiento deliberado del SQL. El navegador puede conservar el estado de una página abierta y las preferencias visuales. No se deben incluir consultas profesionales confidenciales en capturas, commits o informes de errores.

## 5. Verificación y mantenimiento

La suite Pytest incluye pruebas directas de servicios, peticiones al cliente de pruebas de Flask y comprobaciones estáticas del HTML. Las pruebas de regresión cubren errores de entrada, dialectos, internacionalización, cabeceras HTTP, límites y nodos de escritura dentro de SELECT. No sustituyen las pruebas visuales y de interacción en un navegador.

Antes de un cambio de versión, ejecutar desde la raíz:

```bash
python -m pytest
ruff check .
ruff format --check .
python -m pip check
git diff --check
```

Para modificaciones de JavaScript, si Node.js está disponible, se puede verificar la sintaxis mediante `node --check ruta/del/archivo.js`. Si se modifica el editor, seguir [su guía de compilación](../herramientas/editor-sql/README.md). La comprobación de calidad se realiza localmente; no hay una integración continua configurada.
