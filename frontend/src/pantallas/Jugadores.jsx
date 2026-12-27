import { useEffect, useState } from "react";

import { cambiarJugador, obtenerJugadores } from "../api.js";
import { Cargando, Error, Vacio } from "../componentes/Estado.jsx";
import { POSICIONES } from "../formato.js";

function FilaJugador({ jugador, alGuardar }) {
  const [borrador, setBorrador] = useState(jugador);
  const [estado, setEstado] = useState(null); // null · "guardando" · "guardado" · mensaje de error

  const cambiado =
    borrador.alias !== jugador.alias ||
    (borrador.dorsal ?? null) !== (jugador.dorsal ?? null) ||
    (borrador.posicion ?? "") !== (jugador.posicion ?? "") ||
    borrador.activo !== jugador.activo;

  async function guardar() {
    setEstado("guardando");
    try {
      const actualizado = await cambiarJugador(jugador.id, {
        alias: borrador.alias.trim(),
        dorsal: borrador.dorsal === "" || borrador.dorsal === null ? null : Number(borrador.dorsal),
        posicion: borrador.posicion || null,
        activo: borrador.activo,
      });
      alGuardar(actualizado);
      setBorrador(actualizado);
      setEstado("guardado");
    } catch (e) {
      setEstado(e.message);
    }
  }

  const poner = (campo) => (e) =>
    setBorrador({ ...borrador, [campo]: e.target.type === "checkbox" ? e.target.checked : e.target.value });

  return (
    <tr className={jugador.activo ? "" : "inactivo"}>
      <td>
        <input className="campo" value={borrador.alias} onChange={poner("alias")} />
      </td>
      <td className="oculto-movil">{jugador.nombre_catapult}</td>
      <td>
        <input className="campo campo-corto" type="number" min="1" max="99" value={borrador.dorsal ?? ""} onChange={poner("dorsal")} />
      </td>
      <td>
        <select className="campo" value={borrador.posicion ?? ""} onChange={poner("posicion")}>
          {POSICIONES.map((p) => (
            <option key={p} value={p}>
              {p || "—"}
            </option>
          ))}
        </select>
      </td>
      <td>
        <label className="interruptor">
          <input type="checkbox" checked={borrador.activo} onChange={poner("activo")} />
          {borrador.activo ? "Sí" : "No"}
        </label>
      </td>
      <td className="derecha">
        {cambiado ? (
          <button className="boton boton-pequeno" onClick={guardar} disabled={estado === "guardando"}>
            {estado === "guardando" ? "…" : "Guardar"}
          </button>
        ) : estado === "guardado" ? (
          <span className="texto-ok">Guardado</span>
        ) : null}
        {estado && !["guardando", "guardado"].includes(estado) && <small className="texto-error">{estado}</small>}
      </td>
    </tr>
  );
}

export default function Jugadores() {
  const [jugadores, setJugadores] = useState(null);
  const [error, setError] = useState(null);

  useEffect(() => {
    obtenerJugadores().then(setJugadores).catch((e) => setError(e.message));
  }, []);

  if (error) return <Error mensaje={error} />;
  if (!jugadores) return <Cargando />;
  if (!jugadores.length) {
    return (
      <Vacio>
        Los jugadores se crean solos al <a href="#/importar">importar los CTR</a>.
      </Vacio>
    );
  }

  const reemplazar = (actualizado) =>
    setJugadores((lista) => lista.map((j) => (j.id === actualizado.id ? actualizado : j)));

  return (
    <section>
      <div className="titulo">
        <div>
          <h1>Jugadores</h1>
          <p className="subtitulo">
            El alias es el nombre que sale en todo el panel. Los jugadores dados de baja no aparecen en el semáforo.
          </p>
        </div>
      </div>
      <div className="panel">
        <table className="tabla">
          <thead>
            <tr>
              <th>Alias</th>
              <th className="oculto-movil">Nombre en Catapult</th>
              <th>Dorsal</th>
              <th>Posición</th>
              <th>Activo</th>
              <th />
            </tr>
          </thead>
          <tbody>
            {jugadores.map((j) => (
              <FilaJugador key={j.id} jugador={j} alGuardar={reemplazar} />
            ))}
          </tbody>
        </table>
      </div>
    </section>
  );
}
