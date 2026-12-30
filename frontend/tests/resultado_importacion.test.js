// npm test · Vite compila el JSX y React lo pinta como texto: no hace falta navegador ni más librerías.
import assert from "node:assert/strict";
import { after, before, test } from "node:test";

import { createElement } from "react";
import { renderToStaticMarkup } from "react-dom/server";
import { createServer } from "vite";

let vite;
let Resultado;

before(async () => {
  vite = await createServer({ server: { middlewareMode: true, ws: false }, appType: "custom", logLevel: "error", optimizeDeps: { noDiscovery: true } });
  Resultado = (await vite.ssrLoadModule("/src/componentes/ResultadoImportacion.jsx")).default;
});
after(() => vite.close());

const pintar = (archivos) =>
  renderToStaticMarkup(
    createElement(Resultado, {
      resultado: { importados: 1, con_error: 0, sesiones_nuevas: 1, filas_guardadas: 2, archivos },
    }),
  );

const importacion = (avisos) => ({
  nueva: true,
  sesiones_nuevas: 1,
  filas_guardadas: 2,
  sesiones_ya_existentes: 0,
  avisos,
});

test("enseña todos los avisos de cada archivo", () => {
  const html = pintar([
    { archivo: "a.csv", ok: true, importacion: importacion(["Falta Player Load", "3 valores vacíos"]) },
  ]);
  assert.match(html, /Aviso: Falta Player Load/);
  assert.match(html, /3 valores vacíos/);
});

test("sin avisos no enseña ninguno, y un archivo con error enseña su error", () => {
  const html = pintar([
    { archivo: "a.csv", ok: true, importacion: importacion([]) },
    { archivo: "b.csv", ok: false, error: "Mal formado\ndetalle", importacion: null },
  ]);
  assert.doesNotMatch(html, /Aviso:/);
  assert.match(html, /Mal formado/);
});
