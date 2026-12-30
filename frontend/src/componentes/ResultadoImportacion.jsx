// Qué ha pasado con cada archivo de un lote, con los avisos del importador.
import { CheckCircle2, FileSpreadsheet, Rows3, XCircle } from "lucide-react";

import { BOTON, Cifra, Tarjeta } from "./ui.jsx";

export default function ResultadoImportacion({ resultado }) {
  return (
    <Tarjeta titulo="Resultado">
      <div className="grid grid-cols-2 gap-3 lg:grid-cols-4">
        <Cifra icono={CheckCircle2} nombre="Importados" valor={resultado.importados} tono="text-emerald-400" />
        <Cifra
          icono={XCircle}
          nombre="Con error"
          valor={resultado.con_error}
          tono={resultado.con_error ? "text-red-400" : undefined}
        />
        <Cifra icono={FileSpreadsheet} nombre="Sesiones nuevas" valor={resultado.sesiones_nuevas} />
        <Cifra icono={Rows3} nombre="Filas guardadas" valor={resultado.filas_guardadas} />
      </div>
      <ul className="my-4 max-h-80 divide-y divide-zinc-800/70 overflow-y-auto text-sm">
        {resultado.archivos.map((a, i) => (
          <li key={i} className="py-2">
            <span className={a.ok ? "text-emerald-400" : "text-red-400"}>{a.ok ? "✓" : "✗"}</span>{" "}
            <span className="text-zinc-200">{a.archivo}</span>{" "}
            {a.ok && !a.importacion.nueva && <span className="text-xs text-zinc-500">ya estaba importado</span>}
            {a.ok && a.importacion.nueva && (
              <span className="text-xs text-zinc-500">
                {a.importacion.sesiones_nuevas} sesión(es), {a.importacion.filas_guardadas} jugadores
                {a.importacion.sesiones_ya_existentes > 0 &&
                  " · la sesión ya existía (para reemplazarla, bórrala en Sesiones y vuelve a subir el archivo)"}
              </span>
            )}
            {a.importacion?.avisos.map((aviso) => (
              <p key={aviso} className="mt-1 text-xs text-amber-300">
                Aviso: {aviso}
              </p>
            ))}
            {!a.ok && <p className="mt-1 text-xs text-red-300">{a.error.split("\n")[0]}</p>}
          </li>
        ))}
      </ul>
      <a className={BOTON} href="#/hoy">
        Ver el semáforo
      </a>
    </Tarjeta>
  );
}
