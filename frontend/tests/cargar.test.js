import assert from "node:assert/strict";
import { test } from "node:test";

import { cargar } from "../src/cargar.js";

function pantalla() {
  const estado = { datos: "viejo", error: "error viejo" };
  return [estado, (d) => (estado.datos = d), (e) => (estado.error = e)];
}
const esperar = () => new Promise((listo) => setTimeout(listo, 0));

test("al volver a cargar se quitan el error y los datos anteriores", async () => {
  const [estado, setDatos, setError] = pantalla();
  cargar(() => Promise.resolve("nuevo"), setDatos, setError);
  assert.deepEqual(estado, { datos: null, error: null });
  await esperar();
  assert.deepEqual(estado, { datos: "nuevo", error: null });
});

test("si falla, enseña el error", async () => {
  const [estado, setDatos, setError] = pantalla();
  cargar(() => Promise.reject(new Error("sin conexión")), setDatos, setError);
  await esperar();
  assert.deepEqual(estado, { datos: null, error: "sin conexión" });
});

test("una respuesta que llega tarde no pisa a la siguiente", async () => {
  const [estado, setDatos, setError] = pantalla();
  let responderLenta;
  const cancelar = cargar(() => new Promise((r) => (responderLenta = r)), setDatos, setError);
  cancelar();
  cargar(() => Promise.resolve("14 días"), setDatos, setError);
  await esperar();
  responderLenta("90 días");
  await esperar();
  assert.equal(estado.datos, "14 días");
});
