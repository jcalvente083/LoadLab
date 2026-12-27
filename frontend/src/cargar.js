// Carga de datos para un useEffect: empieza sin datos ni error, y devuelve la función que la cancela.
// Cancelada, su respuesta se ignora: si llega tarde, no pisa la de la petición siguiente.
export function cargar(pedir, setDatos, setError) {
  let vigente = true;
  setDatos(null);
  setError(null);
  pedir()
    .then((datos) => vigente && setDatos(datos))
    .catch((e) => vigente && setError(e.message));
  return () => {
    vigente = false;
  };
}
