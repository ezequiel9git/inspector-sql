import { build } from "esbuild";
import { readFile, writeFile, readdir, mkdir } from "node:fs/promises";
import { resolve } from "node:path";

const destino = resolve("../../aplicacion/static/vendor");
await mkdir(destino, { recursive: true });

const resultado = await build({
    entryPoints: ["editor.mjs"],
    outfile: resolve(destino, "editor-sql.js"),
    bundle: true,
    minify: true,
    format: "iife",
    target: ["es2020"],
    legalComments: "inline",
    metafile: true
});

// Conservamos los textos de licencia de cada paquete incluido en el bundle.
const paquetes = new Set();
for (const entrada of Object.keys(resultado.metafile.inputs)) {
    const coincidencia = entrada.match(/node_modules\/((?:@[^/]+\/)?[^/]+)\//);
    if (coincidencia) paquetes.add(coincidencia[1]);
}
const partes = ["Inspector SQL — Licencias de terceros del editor empaquetado\n"];
for (const nombre of [...paquetes].sort()) {
    const ruta = resolve("node_modules", nombre);
    const datos = JSON.parse(await readFile(resolve(ruta, "package.json"), "utf8"));
    const archivos = (await readdir(ruta)).filter(archivo => /^(license|licence|copying|notice)(\.|$)/i.test(archivo));
    if (!archivos.length) throw new Error(`Licencia no localizada: ${nombre}`);
    partes.push(`=== ${nombre} ${datos.version} — ${datos.license} ===`);
    for (const archivo of archivos) partes.push(await readFile(resolve(ruta, archivo), "utf8"));
}
await writeFile(resolve(destino, "LICENCIAS-editor.txt"), partes.join("\n\n"));
console.log(`Editor compilado. Licencias incluidas: ${paquetes.size} paquetes.`);
