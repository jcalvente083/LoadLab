import { useEffect, useState } from "react";

import { obtenerHoy } from "../api.js";
import Alertas from "../componentes/Alertas.jsx";
import { Cargando, Error, Vacio } from "../componentes/Estado.jsx";
import { PuntoZona } from "../componentes/Zona.jsx";
import { fechaLarga, num, ZONAS } from "../formato.js";

const FILTROS = ["todos", "rojo", "ambar", "verde"];

export default function Hoy() {
  const [datos, setDatos] = useState(null);
  const [error, setError] = useState(null);
  const [filtro, setFiltro] = useState("todos");

  useEffect(() => {
    obtenerHoy().then(setDatos).catch((e) => setError(e.message));
  }, []);

  if (error) return <Error mensaje={error} />;
  if (!datos) return <Cargando />;
  if (!datos.jugadores.length) {
    return (
      <Vacio>
        Todavía no hay datos. <a href="#/importar">Importa los CTR de Catapult</a> para ver el semáforo.
      </Vacio>
    );
  }

  const cuantos = (zona) => datos.jugadores.filter((j) => j.zona === zona).length;
  const jugadores = datos.jugadores.filter((j) => filtro === "todos" || j.zona === filtro);
  const conAlertas = datos.jugadores.filter((j) => j.alertas.length).length;

  return (
    <section>
      <div className="titulo">
        <div>
          <h1>Semáforo</h1>
          <p className="subtitulo">Último día con datos: {fechaLarga(datos.fecha)}</p>
        </div>
      </div>

      <div className="resumen">
        {["rojo", "ambar", "verde"].map((zona) => (
          <div key={zona} className="tarjeta-resumen" style={{ "--color": ZONAS[zona].color }}>
            <span className="cifra">{cuantos(zona)}</span>
            <span>{ZONAS[zona].nombre}</span>
          </div>
        ))}
        <div className="tarjeta-resumen" style={{ "--color": "var(--acento)" }}>
          <span className="cifra">{conAlertas}</span>
          <span>Con alertas</span>
        </div>
      </div>

      <div className="filtros">
        {FILTROS.map((f) => (
          <button key={f} className={filtro === f ? "activo" : ""} onClick={() => setFiltro(f)}>
            {f === "todos" ? `Todos (${datos.jugadores.length})` : `${ZONAS[f].nombre} (${cuantos(f)})`}
          </button>
        ))}
      </div>

      <ul className="lista-jugadores">
        {jugadores.map((j) => (
          <li key={j.jugador_id}>
            <a className="fila-jugador" href={`#/jugador/${j.jugador_id}`}>
              <div className="fila-principal">
                <PuntoZona zona={j.zona} />
                <span className="alias">{j.alias}</span>
                <span className="acwr" style={{ color: ZONAS[j.zona].color }}>
                  {num(j.acwr)}
                  <small>agudo:crónico</small>
                </span>
                <span className="dato">
                  {num(j.carga_hoy, 0)}
                  <small>carga hoy</small>
                </span>
                <span className="dato oculto-movil">
                  {num(j.aguda, 1)} / {num(j.cronica, 1)}
                  <small>aguda / crónica</small>
                </span>
              </div>
              <Alertas alertas={j.alertas} />
            </a>
          </li>
        ))}
      </ul>

      <p className="nota">
        Aguda y crónica: carga media diaria (Player Load) de los últimos 7 y 28 días, contando los días sin sesión como
        0. Las alertas «Regla» salen de los umbrales configurados por el cuerpo técnico.
      </p>
    </section>
  );
}
