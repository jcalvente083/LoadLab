// Qué ha pasado con cada archivo de un lote, con los avisos del importador.

export default function ResultadoImportacion({ resultado }) {
  return (
    <div className="panel">
      <h2>Resultado</h2>
      <div className="resumen">
        <div className="tarjeta-resumen" style={{ "--color": "var(--verde)" }}>
          <span className="cifra">{resultado.importados}</span>
          <span>Importados</span>
        </div>
        <div className="tarjeta-resumen" style={{ "--color": "var(--rojo)" }}>
          <span className="cifra">{resultado.con_error}</span>
          <span>Con error</span>
        </div>
        <div className="tarjeta-resumen">
          <span className="cifra">{resultado.sesiones_nuevas}</span>
          <span>Sesiones nuevas</span>
        </div>
        <div className="tarjeta-resumen">
          <span className="cifra">{resultado.filas_guardadas}</span>
          <span>Filas guardadas</span>
        </div>
      </div>
      <ul className="lista-archivos">
        {resultado.archivos.map((a, i) => (
          <li key={i} className={a.ok ? "" : "con-error"}>
            <span>{a.ok ? "✓" : "✗"}</span> {a.archivo}
            {a.ok && !a.importacion.nueva && <small>ya estaba importado</small>}
            {a.ok && a.importacion.nueva && (
              <small>
                {a.importacion.sesiones_nuevas} sesión(es), {a.importacion.filas_guardadas} jugadores
                {a.importacion.sesiones_ya_existentes > 0 && " · la sesión ya existía (para reemplazarla, bórrala en Sesiones y vuelve a subir el archivo)"}
              </small>
            )}
            {a.importacion?.avisos.map((aviso) => (
              <small key={aviso} className="texto-aviso">
                Aviso: {aviso}
              </small>
            ))}
            {!a.ok && <small className="texto-error">{a.error.split("\n")[0]}</small>}
          </li>
        ))}
      </ul>
      <a className="boton" href="#/hoy">
        Ver el semáforo
      </a>
    </div>
  );
}
