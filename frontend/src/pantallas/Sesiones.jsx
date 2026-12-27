import { useEffect, useState } from "react";

import { borrarSesion, obtenerSesiones } from "../api.js";
import { Cargando, Error, Vacio } from "../componentes/Estado.jsx";
import { fechaCorta, fechaLarga } from "../formato.js";

export default function Sesiones() {
  const [sesiones, setSesiones] = useState(null);
  const [error, setError] = useState(null);
  const [borrando, setBorrando] = useState(null); // id de la sesión que se está borrando
  const [errorBorrar, setErrorBorrar] = useState(null);

  useEffect(() => {
    obtenerSesiones().then(setSesiones).catch((e) => setError(e.message));
  }, []);

  async function borrar(sesion) {
    const pregunta =
      `¿Borrar la sesión del ${fechaLarga(sesion.fecha)} (${sesion.hora}) y los datos de sus ` +
      `${sesion.jugadores} jugadores? Para recuperarla habrá que volver a importar su CTR.`;
    if (!window.confirm(pregunta)) return;
    setBorrando(sesion.id);
    setErrorBorrar(null);
    try {
      await borrarSesion(sesion.id);
      setSesiones((lista) => lista.filter((s) => s.id !== sesion.id));
    } catch (e) {
      setErrorBorrar(e.message);
    } finally {
      setBorrando(null);
    }
  }

  if (error) return <Error mensaje={error} />;
  if (!sesiones) return <Cargando />;
  if (!sesiones.length) {
    return (
      <Vacio>
        No hay sesiones. <a href="#/importar">Importa los CTR de Catapult</a>.
      </Vacio>
    );
  }

  return (
    <section>
      <div className="titulo">
        <div>
          <h1>Sesiones</h1>
          <p className="subtitulo">{sesiones.length} sesiones importadas, de la más reciente a la más antigua.</p>
        </div>
      </div>
      {errorBorrar && <div className="estado estado-error">No se ha podido borrar: {errorBorrar}</div>}
      <div className="panel">
        <table className="tabla">
          <thead>
            <tr>
              <th>Día</th>
              <th>Hora</th>
              <th>MD</th>
              <th>Tipo</th>
              <th className="derecha">Jugadores</th>
              <th />
            </tr>
          </thead>
          <tbody>
            {sesiones.map((s) => (
              <tr key={s.id}>
                <td>{fechaCorta(s.fecha)}</td>
                <td>{s.hora}</td>
                <td>{s.md ?? "—"}</td>
                <td>
                  <span className={`insignia insignia-${s.tipo}`}>{s.tipo}</span>
                </td>
                <td className="derecha">{s.jugadores}</td>
                <td className="derecha">
                  <button
                    className="boton boton-secundario boton-pequeno"
                    onClick={() => borrar(s)}
                    disabled={borrando !== null}
                  >
                    {borrando === s.id ? "…" : "Borrar"}
                  </button>
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </section>
  );
}
