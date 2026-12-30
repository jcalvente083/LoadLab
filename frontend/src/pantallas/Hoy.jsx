import { useEffect, useState } from "react";
import { Activity, Bell, Gauge, ShieldAlert } from "lucide-react";

import { obtenerHoy } from "../api.js";
import Alertas from "../componentes/Alertas.jsx";
import { Cargando, Error, Vacio } from "../componentes/Estado.jsx";
import { Cabecera, Cifra, Filtros, TarjetaTabla, Td, Th, Titulo } from "../componentes/ui.jsx";
import { EtiquetaZona } from "../componentes/Zona.jsx";
import { fechaLarga, num, zonaDe, ZONAS } from "../formato.js";

const FILTROS = ["todos", "rojo", "ambar", "verde"];
const ICONOS = { rojo: ShieldAlert, ambar: Activity, verde: Gauge };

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
    <section className="space-y-6">
      <Titulo subtitulo={`Último día con datos: ${fechaLarga(datos.fecha)}`}>Semáforo</Titulo>

      <div className="grid grid-cols-2 gap-3 lg:grid-cols-4">
        {["rojo", "ambar", "verde"].map((zona) => (
          <Cifra
            key={zona}
            icono={ICONOS[zona]}
            nombre={ZONAS[zona].nombre}
            valor={cuantos(zona)}
            tono={ZONAS[zona].texto}
          />
        ))}
        <Cifra icono={Bell} nombre="Con alertas" valor={conAlertas} />
      </div>

      <TarjetaTabla
        barra={
          <Filtros
            activo={filtro}
            alElegir={setFiltro}
            opciones={FILTROS.map((f) => ({
              valor: f,
              texto: f === "todos" ? "Todos" : ZONAS[f].nombre,
              cuantos: f === "todos" ? datos.jugadores.length : cuantos(f),
            }))}
          />
        }
      >
        <Cabecera>
          <Th>Jugador</Th>
          <Th>Agudo:crónico</Th>
          <Th className="hidden sm:table-cell">Zona</Th>
          <Th derecha>Carga hoy</Th>
          <Th derecha className="hidden md:table-cell">
            Aguda / crónica
          </Th>
          <Th className="hidden lg:table-cell">Alertas</Th>
        </Cabecera>
        {/* Un <tbody> por jugador: en pantallas pequeñas sus alertas van en una segunda fila, a todo el ancho */}
        {jugadores.map((j) => (
          <tbody
            key={j.jugador_id}
            onClick={() => (window.location.hash = `#/jugador/${j.jugador_id}`)}
            className="cursor-pointer border-b border-zinc-800/70 transition-colors last:border-0 hover:bg-zinc-800/40"
          >
            <tr>
              <Td>
                <a
                  href={`#/jugador/${j.jugador_id}`}
                  onClick={(e) => e.stopPropagation()}
                  className="font-medium text-zinc-100 hover:underline"
                >
                  {j.alias}
                </a>
              </Td>
              <Td>
                <div className="flex items-center gap-3">
                  <div className="hidden h-1.5 w-24 overflow-hidden rounded-full bg-zinc-800 sm:block">
                    <div
                      className={`h-full rounded-full ${zonaDe(j.zona).barra}`}
                      style={{ width: `${Math.min(100, ((j.acwr ?? 0) / 2) * 100)}%` }}
                    />
                  </div>
                  <span className={`tabular-nums ${zonaDe(j.zona).texto}`}>{num(j.acwr)}</span>
                </div>
              </Td>
              <Td className="hidden sm:table-cell">
                <EtiquetaZona zona={j.zona} />
              </Td>
              <Td derecha>{num(j.carga_hoy, 0)}</Td>
              <Td derecha className="hidden whitespace-nowrap text-zinc-400 md:table-cell">
                {num(j.aguda, 1)} / {num(j.cronica, 1)}
              </Td>
              <Td className="hidden lg:table-cell">
                <Alertas alertas={j.alertas} />
              </Td>
            </tr>
            {j.alertas.length > 0 && (
              <tr className="lg:hidden">
                <td colSpan={5} className="px-4 pb-3">
                  <Alertas alertas={j.alertas} />
                </td>
              </tr>
            )}
          </tbody>
        ))}
        {jugadores.length === 0 && (
          <tbody>
            <tr>
              <td colSpan={6} className="px-4 py-10 text-center text-zinc-500">
                Ningún jugador en esta zona.
              </td>
            </tr>
          </tbody>
        )}
      </TarjetaTabla>

      <p className="text-xs text-zinc-600">
        Aguda y crónica: carga media diaria (Player Load) de los últimos 7 y 28 días, contando los días sin sesión como
        0. Las alertas «Regla» salen de los umbrales configurados por el cuerpo técnico.
      </p>
    </section>
  );
}
