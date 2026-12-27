// Mensajes comunes: cargando, error y vacío.

export function Cargando() {
  return <p className="estado">Cargando…</p>;
}

export function Error({ mensaje }) {
  return (
    <div className="estado estado-error">
      <strong>No se ha podido cargar.</strong> {mensaje}
      <small>¿Está arrancada la API? uv run uvicorn panel.api:app --reload</small>
    </div>
  );
}

export function Vacio({ children }) {
  return <div className="estado estado-vacio">{children}</div>;
}
