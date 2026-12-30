import {
  Bar,
  CartesianGrid,
  Cell,
  ComposedChart,
  Line,
  LineChart,
  ReferenceArea,
  ReferenceLine,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";

import { fechaCorta, num, UMBRALES_ACWR, ZONAS, zonaDe } from "../formato.js";

const EJES = { stroke: "#71717a", fontSize: 11, tickLine: false, axisLine: false };

// Los colores de la gráfica de carga (la leyenda de la ficha usa los mismos)
export const COLORES = { entreno: "#52525b", partido: "#60a5fa", aguda: "#fbbf24", cronica: "#e4e4e7" };

const TOOLTIP = "flex flex-col gap-0.5 rounded-lg border border-zinc-700 bg-zinc-900 px-3 py-2 text-xs text-zinc-400";

function etiquetaDia(dia) {
  return dia.md ? `${fechaCorta(dia.fecha)} · ${dia.md}` : fechaCorta(dia.fecha);
}

function TooltipCarga({ active, payload }) {
  if (!active || !payload?.length) return null;
  const dia = payload[0].payload;
  return (
    <div className={TOOLTIP}>
      <strong className="font-semibold text-zinc-100">{etiquetaDia(dia)}</strong>
      <span>Carga del día: {num(dia.carga, 1)}</span>
      <span>Aguda (7 d): {num(dia.aguda, 1)}</span>
      <span>Crónica (28 d): {num(dia.cronica, 1)}</span>
    </div>
  );
}

function TooltipAcwr({ active, payload }) {
  if (!active || !payload?.length) return null;
  const dia = payload[0].payload;
  return (
    <div className={TOOLTIP}>
      <strong className="font-semibold text-zinc-100">{etiquetaDia(dia)}</strong>
      <span>Agudo:crónico: {num(dia.acwr)}</span>
    </div>
  );
}

export function GraficaCarga({ dias }) {
  return (
    <ResponsiveContainer width="100%" height={260}>
      <ComposedChart data={dias} margin={{ top: 8, right: 8, left: -12, bottom: 0 }}>
        <CartesianGrid stroke="#27272a" vertical={false} />
        <XAxis dataKey="fecha" tickFormatter={fechaCorta} {...EJES} minTickGap={24} />
        <YAxis {...EJES} />
        <Tooltip content={<TooltipCarga />} cursor={{ fill: "#27272a" }} />
        <Bar dataKey="carga" name="Carga del día" radius={[3, 3, 0, 0]}>
          {dias.map((dia) => (
            <Cell key={dia.fecha} fill={dia.md === "MD" ? COLORES.partido : COLORES.entreno} />
          ))}
        </Bar>
        <Line type="monotone" dataKey="aguda" name="Aguda (7 d)" stroke={COLORES.aguda} strokeWidth={2} dot={false} />
        <Line type="monotone" dataKey="cronica" name="Crónica (28 d)" stroke={COLORES.cronica} strokeWidth={2} dot={false} strokeDasharray="5 4" />
      </ComposedChart>
    </ResponsiveContainer>
  );
}

export function GraficaAcwr({ dias }) {
  const zonaActual = zonaDe(dias.at(-1)?.zona);
  const maximo = Math.ceil((Math.max(2, ...dias.map((d) => d.acwr ?? 0)) + 0.1) * 2) / 2;
  // Marcas del eje en los umbrales de las zonas, y después de medio en medio
  const marcas = [0, UMBRALES_ACWR.bajo, UMBRALES_ACWR.alto, UMBRALES_ACWR.muyAlto];
  for (let v = 2; v <= maximo; v += 0.5) marcas.push(v);
  return (
    <ResponsiveContainer width="100%" height={260}>
      <LineChart data={dias} margin={{ top: 8, right: 8, left: -12, bottom: 0 }}>
        {/* Bandas de las zonas (las mismas que el semáforo) */}
        <ReferenceArea y1={0} y2={UMBRALES_ACWR.bajo} fill={ZONAS.ambar.color} fillOpacity={0.07} />
        <ReferenceArea y1={UMBRALES_ACWR.bajo} y2={UMBRALES_ACWR.alto} fill={ZONAS.verde.color} fillOpacity={0.08} />
        <ReferenceArea y1={UMBRALES_ACWR.alto} y2={UMBRALES_ACWR.muyAlto} fill={ZONAS.ambar.color} fillOpacity={0.07} />
        <ReferenceArea y1={UMBRALES_ACWR.muyAlto} y2={maximo} fill={ZONAS.rojo.color} fillOpacity={0.08} />
        <ReferenceLine y={1} stroke="#3f3f46" />
        <CartesianGrid stroke="#27272a" vertical={false} />
        <XAxis dataKey="fecha" tickFormatter={fechaCorta} {...EJES} minTickGap={24} />
        <YAxis domain={[0, maximo]} ticks={marcas} tickFormatter={(v) => num(v, 1)} {...EJES} />
        <Tooltip content={<TooltipAcwr />} cursor={{ stroke: "#3f3f46" }} />
        <Line type="monotone" dataKey="acwr" name="Agudo:crónico" stroke={zonaActual.color} strokeWidth={2} dot={false} connectNulls={false} />
      </LineChart>
    </ResponsiveContainer>
  );
}
