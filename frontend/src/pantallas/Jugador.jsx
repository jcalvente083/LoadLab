import { useEffect, useState } from "react";

import { obtenerEvolucion } from "../api.js";
import { cargar } from "../cargar.js";
import { Cargando, Error, Vacio } from "../componentes/Estado.jsx";
import { GraficaAcwr, GraficaCarga } from "../componentes/GraficaEvolucion.jsx";
import { EtiquetaZona } from "../componentes/Zona.jsx";
import { fechaCorta, fechaLarga, num } from "../formato.js";

const PERIODOS = [14, 28, 42, 90];

export default function Jugador({ jugadorId }) {
  const [dias, setDias] = useState(42);
  const [datos, setDatos] = useState(null);
  const [error, setError] = useState(null);

  useEffect(() => cargar(() => obtenerEvolucion(jugadorId, dias), setDatos, setError), [jugadorId, dias]);

  const periodos = (
    <div className="filtros">
      {PERIODOS.map((p) => (
        <button key={p} className={dias === p ? "activo" : ""} onClick={() => setDias(p)}>
          {p} días
        </button>
      ))}
    </div>
  );

  if (error) {
    return (
      <section>
        <a className="volver" href="#/hoy">
          ← Semáforo
        </a>
        {periodos}
        <Error mensaje={error} />
      </section>
    );
  }
  if (!datos) return <Cargando />;

  const ultimo = datos.dias.at(-1);

  return (
    <section>
      <a className="volver" href="#/hoy">
        ← Semáforo
      </a>
      <div className="titulo">
        <div>
          <h1>{datos.alias}</h1>
          {ultimo && <p className="subtitulo">Último día con datos: {fechaLarga(ultimo.fecha)}</p>}
        </div>
        {periodos}
      </div>

      {!ultimo ? (
        <Vacio>Este jugador todavía no tiene sesiones.</Vacio>
      ) : (
        <>
          <div className="resumen">
            <div className="tarjeta-resumen">
              <span className="cifra">{num(ultimo.acwr)}</span>
              <span>Agudo:crónico</span>
            </div>
            <div className="tarjeta-resumen">
              <span className="cifra-texto">
                <EtiquetaZona zona={ultimo.zona} />
              </span>
              <span>Zona</span>
            </div>
            <div className="tarjeta-resumen">
              <span className="cifra">{num(ultimo.aguda, 1)}</span>
              <span>Aguda (7 d)</span>
            </div>
            <div className="tarjeta-resumen">
              <span className="cifra">{num(ultimo.cronica, 1)}</span>
              <span>Crónica (28 d)</span>
            </div>
          </div>

          <div className="panel">
            <h2>Carga diaria</h2>
            <p className="leyenda">
              <span className="muestra" style={{ background: "var(--barra)" }} /> Entreno
              <span className="muestra" style={{ background: "var(--acento)" }} /> Partido
              <span className="muestra linea" style={{ background: "var(--ambar)" }} /> Aguda (7 d)
              <span className="muestra linea discontinua" /> Crónica (28 d)
            </p>
            <GraficaCarga dias={datos.dias} />
          </div>

          <div className="panel">
            <h2>Agudo:crónico</h2>
            <p className="leyenda">Las bandas son las zonas del semáforo. Sin 21 días de histórico no se calcula.</p>
            <GraficaAcwr dias={datos.dias} />
          </div>

          <div className="panel">
            <h2>Última semana</h2>
            <table className="tabla">
              <thead>
                <tr>
                  <th>Día</th>
                  <th>MD</th>
                  <th className="derecha">Carga</th>
                  <th className="derecha">Aguda</th>
                  <th className="derecha">Crónica</th>
                  <th className="derecha">Agudo:crónico</th>
                  <th>Zona</th>
                </tr>
              </thead>
              <tbody>
                {datos.dias
                  .slice(-7)
                  .reverse()
                  .map((dia) => (
                    <tr key={dia.fecha}>
                      <td>{fechaCorta(dia.fecha)}</td>
                      <td>{dia.md ?? "—"}</td>
                      <td className="derecha">{num(dia.carga, 1)}</td>
                      <td className="derecha">{num(dia.aguda, 1)}</td>
                      <td className="derecha">{num(dia.cronica, 1)}</td>
                      <td className="derecha">{num(dia.acwr)}</td>
                      <td>
                        <EtiquetaZona zona={dia.zona} />
                      </td>
                    </tr>
                  ))}
              </tbody>
            </table>
          </div>
        </>
      )}
    </section>
  );
}
