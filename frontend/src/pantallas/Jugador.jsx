import { useEffect, useState } from "react";
import { ArrowLeft } from "lucide-react";

import { obtenerEvolucion } from "../api.js";
import { cargar } from "../cargar.js";
import { Cargando, Error, Vacio } from "../componentes/Estado.jsx";
import { COLORES, GraficaAcwr, GraficaCarga } from "../componentes/GraficaEvolucion.jsx";
import { Cabecera, Filtros, Tarjeta, TarjetaTabla, Td, Th } from "../componentes/ui.jsx";
import { AnilloAcwr, EtiquetaZona } from "../componentes/Zona.jsx";
import { fechaCorta, fechaLarga, num, zonaDe } from "../formato.js";

const PERIODOS = [14, 28, 42, 90];

function Leyenda() {
  const muestra = "inline-block shrink-0";
  return (
    <span className="flex flex-wrap items-center gap-x-4 gap-y-1">
      <span className="inline-flex items-center gap-1.5">
        <span className={`${muestra} h-2.5 w-2.5 rounded-sm`} style={{ background: COLORES.entreno }} /> Entreno
      </span>
      <span className="inline-flex items-center gap-1.5">
        <span className={`${muestra} h-2.5 w-2.5 rounded-sm`} style={{ background: COLORES.partido }} /> Partido
      </span>
      <span className="inline-flex items-center gap-1.5">
        <span className={`${muestra} h-0.5 w-4`} style={{ background: COLORES.aguda }} /> Aguda (7 d)
      </span>
      <span className="inline-flex items-center gap-1.5">
        <span className={`${muestra} w-4 border-t-2 border-dashed`} style={{ borderColor: COLORES.cronica }} /> Crónica (28 d)
      </span>
    </span>
  );
}

export default function Jugador({ jugadorId }) {
  const [dias, setDias] = useState(42);
  const [datos, setDatos] = useState(null);
  const [error, setError] = useState(null);

  useEffect(() => cargar(() => obtenerEvolucion(jugadorId, dias), setDatos, setError), [jugadorId, dias]);

  const volver = (
    <a
      className="inline-flex items-center gap-1.5 text-sm text-zinc-400 transition-colors hover:text-zinc-200"
      href="#/hoy"
    >
      <ArrowLeft className="h-4 w-4" /> Semáforo
    </a>
  );
  const periodos = (
    <Filtros activo={dias} alElegir={setDias} opciones={PERIODOS.map((p) => ({ valor: p, texto: `${p} días` }))} />
  );

  if (error) {
    return (
      <section className="space-y-4">
        {volver}
        {periodos}
        <Error mensaje={error} />
      </section>
    );
  }
  if (!datos) return <Cargando />;

  const ultimo = datos.dias.at(-1);

  return (
    <section className="space-y-6">
      {volver}

      <div className="flex flex-col gap-5 rounded-xl border border-zinc-800 bg-zinc-900/60 p-5 sm:flex-row sm:items-center">
        {ultimo && <AnilloAcwr acwr={ultimo.acwr} zona={ultimo.zona} />}
        <div className="flex-1">
          <div className="flex flex-wrap items-center gap-3">
            <h1 className="text-xl font-semibold text-zinc-100">{datos.alias}</h1>
            {ultimo && <EtiquetaZona zona={ultimo.zona} />}
          </div>
          {ultimo && (
            <>
              <p className="mt-1 text-sm text-zinc-500">Último día con datos: {fechaLarga(ultimo.fecha)}</p>
              <p className="mt-3 flex flex-wrap gap-x-6 gap-y-1 text-sm text-zinc-400">
                <span>
                  Aguda (7 d){" "}
                  <span className="font-medium tabular-nums text-zinc-100">{num(ultimo.aguda, 1)}</span>
                </span>
                <span>
                  Crónica (28 d){" "}
                  <span className="font-medium tabular-nums text-zinc-100">{num(ultimo.cronica, 1)}</span>
                </span>
              </p>
            </>
          )}
        </div>
        {periodos}
      </div>

      {!ultimo ? (
        <Vacio>Este jugador todavía no tiene sesiones.</Vacio>
      ) : (
        <>
          <div className="grid items-start gap-6 lg:grid-cols-2">
            <Tarjeta titulo="Carga diaria" subtitulo={<Leyenda />}>
              <GraficaCarga dias={datos.dias} />
            </Tarjeta>
            <Tarjeta
              titulo="Agudo:crónico"
              subtitulo="Las bandas son las zonas del semáforo. Sin 21 días de histórico no se calcula."
            >
              <GraficaAcwr dias={datos.dias} />
            </Tarjeta>
          </div>

          <TarjetaTabla barra={<h2 className="text-sm font-semibold text-zinc-100">Última semana</h2>}>
            <Cabecera>
              <Th>Día</Th>
              <Th>MD</Th>
              <Th derecha>Carga</Th>
              <Th derecha>Aguda</Th>
              <Th derecha>Crónica</Th>
              <Th derecha>Agudo:crónico</Th>
              <Th>Zona</Th>
            </Cabecera>
            <tbody className="divide-y divide-zinc-800/70">
              {datos.dias
                .slice(-7)
                .reverse()
                .map((dia) => (
                  <tr key={dia.fecha} className="transition-colors hover:bg-zinc-800/40">
                    <Td className="whitespace-nowrap font-medium text-zinc-100">{fechaCorta(dia.fecha)}</Td>
                    <Td className="text-zinc-400">{dia.md ?? "—"}</Td>
                    <Td derecha>{num(dia.carga, 1)}</Td>
                    <Td derecha>{num(dia.aguda, 1)}</Td>
                    <Td derecha>{num(dia.cronica, 1)}</Td>
                    <Td derecha className={zonaDe(dia.zona).texto}>
                      {num(dia.acwr)}
                    </Td>
                    <Td>
                      <EtiquetaZona zona={dia.zona} />
                    </Td>
                  </tr>
                ))}
            </tbody>
          </TarjetaTabla>
        </>
      )}
    </section>
  );
}
