# Editor SQL local de Inspector SQL

La aplicación Flask utiliza el archivo generado `aplicacion/static/vendor/editor-sql.js`.
Los usuarios de Inspector SQL **no necesitan Node.js, npm ni conexión a Internet** para utilizarlo.

## Modificar o actualizar el editor (opcional)

En un entorno de desarrollo que disponga de Node.js y npm:

```bash
cd herramientas/editor-sql
npm ci
npm run build
```

El archivo `editor.mjs` contiene el código fuente del adaptador de CodeMirror, el tema,
los dialectos y las funciones de interacción. `empaquetar.mjs` usa esbuild para agrupar
las dependencias y generar el archivo local junto con `LICENCIAS-editor.txt`.

Se versionan los archivos de código, el lock de dependencias y los recursos compilados.
La carpeta `node_modules/` está excluida. No modificar manualmente el archivo compilado.

CodeMirror y sus paquetes incluidos se distribuyen bajo las licencias recogidas
en `aplicacion/static/vendor/LICENCIAS-editor.txt`. El paquete SQL habilita los dialectos
Oracle (PL/SQL), PostgreSQL, MySQL, SQL Server y SQLite para fines de edición, no de validación.
La validación corresponde a SQLGlot en el servidor Flask. Las sugerencias se limitan a
palabras reservadas y funciones reconocidas por el dialecto: no se consulta ningún catálogo.
