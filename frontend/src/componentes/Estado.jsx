// Mensajes comunes: cargando, error y vacío.
import { AlertCircle, Loader2 } from "lucide-react";

export function Cargando() {
  return (
    <div className="flex items-center justify-center gap-2 py-24 text-sm text-zinc-500">
      <Loader2 className="h-4 w-4 animate-spin" />
      Cargando…
    </div>
  );
}

export function CajaError({ children }) {
  return (
    <div className="flex items-start gap-3 rounded-xl border border-red-500/30 bg-red-500/10 p-4 text-sm text-red-300">
      <AlertCircle className="mt-0.5 h-4 w-4 shrink-0" />
      <div>{children}</div>
    </div>
  );
}

export function Error({ mensaje }) {
  return (
    <CajaError>
      <strong className="font-semibold">No se ha podido cargar.</strong> {mensaje}
      <p className="mt-1 text-xs text-red-300/70">
        ¿Está arrancada la API? <code>uv run uvicorn panel.api:app --reload</code>
      </p>
    </CajaError>
  );
}

export function Vacio({ children }) {
  return (
    <div className="rounded-xl border border-zinc-800 bg-zinc-900/60 px-5 py-10 text-center text-sm text-zinc-500 [&_a]:font-medium [&_a]:text-zinc-100 [&_a]:hover:underline">
      {children}
    </div>
  );
}
