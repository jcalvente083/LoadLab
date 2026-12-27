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

import { fechaCorta, num, UMBRALES_ACWR } from "../formato.js";

const EJES = { stroke: "var(--texto-suave)", fontSize: 11, tickLine: false };

function etiquetaDia(dia) {
  return dia.md ? `${fechaCorta(dia.fecha)} · ${dia.md}` : fechaCorta(dia.fecha);
}

function TooltipCarga({ active, payload }) {
  if (!active || !payload?.length) return null;
  const dia = payload[0].payload;
  return (
    <div className="tooltip">
      <strong>{etiquetaDia(dia)}</strong>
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
    <div className="tooltip">
      <strong>{etiquetaDia(dia)}</strong>
      <span>Agudo:crónico: {num(dia.acwr)}</span>
    </div>
  );
}

export function GraficaCarga({ dias }) {
  return (
    <ResponsiveContainer width="100%" height={260}>
      <ComposedChart data={dias} margin={{ top: 8, right: 8, left: -12, bottom: 0 }}>
        <CartesianGrid stroke="var(--borde)" vertical={false} />
        <XAxis dataKey="fecha" tickFormatter={fechaCorta} {...EJES} minTickGap={24} />
        <YAxis {...EJES} />
        <Tooltip content={<TooltipCarga />} cursor={{ fill: "rgba(255,255,255,0.04)" }} />
        <Bar dataKey="carga" name="Carga del día" radius={[3, 3, 0, 0]}>
          {dias.map((dia) => (
            <Cell key={dia.fecha} fill={dia.md === "MD" ? "var(--acento)" : "var(--barra)"} />
          ))}
        </Bar>
        <Line dataKey="aguda" name="Aguda (7 d)" stroke="var(--ambar)" strokeWidth={2} dot={false} />
        <Line dataKey="cronica" name="Crónica (28 d)" stroke="var(--texto)" strokeWidth={2} dot={false} strokeDasharray="5 4" />
      </ComposedChart>
    </ResponsiveContainer>
  );
}

export function GraficaAcwr({ dias }) {
  const maximo = Math.ceil((Math.max(2, ...dias.map((d) => d.acwr ?? 0)) + 0.1) * 2) / 2;
  // Marcas del eje en los umbrales de las zonas, y después de medio en medio
  const marcas = [0, UMBRALES_ACWR.bajo, UMBRALES_ACWR.alto, UMBRALES_ACWR.muyAlto];
  for (let v = 2; v <= maximo; v += 0.5) marcas.push(v);
  return (
    <ResponsiveContainer width="100%" height={200}>
      <LineChart data={dias} margin={{ top: 8, right: 8, left: -12, bottom: 0 }}>
        {/* Bandas de las zonas (las mismas que el semáforo) */}
        <ReferenceArea y1={0} y2={UMBRALES_ACWR.bajo} fill="var(--ambar)" fillOpacity={0.07} />
        <ReferenceArea y1={UMBRALES_ACWR.bajo} y2={UMBRALES_ACWR.alto} fill="var(--verde)" fillOpacity={0.08} />
        <ReferenceArea y1={UMBRALES_ACWR.alto} y2={UMBRALES_ACWR.muyAlto} fill="var(--ambar)" fillOpacity={0.07} />
        <ReferenceArea y1={UMBRALES_ACWR.muyAlto} y2={maximo} fill="var(--rojo)" fillOpacity={0.08} />
        <ReferenceLine y={1} stroke="var(--borde-fuerte)" />
        <CartesianGrid stroke="var(--borde)" vertical={false} />
        <XAxis dataKey="fecha" tickFormatter={fechaCorta} {...EJES} minTickGap={24} />
        <YAxis domain={[0, maximo]} ticks={marcas} tickFormatter={(v) => num(v, 1)} {...EJES} />
        <Tooltip content={<TooltipAcwr />} />
        <Line dataKey="acwr" name="Agudo:crónico" stroke="var(--acento)" strokeWidth={2.5} dot={false} connectNulls={false} />
      </LineChart>
    </ResponsiveContainer>
  );
}
