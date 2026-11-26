import { CartesianGrid, Dot, Line, LineChart, ReferenceArea, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import type { TrendSeries } from "@/lib/types";
import { FLAG_COLOR, formatDate, formatNumber } from "@/lib/utils";

export function TrendChart({ series }: { series: TrendSeries }) {
  const data = series.points.map((p) => ({ ...p, label: formatDate(p.date) }));
  const values = data.map((d) => d.value);
  const lo = Math.min(...values, series.ref_low ?? Infinity);
  const hi = Math.max(...values, series.ref_high ?? -Infinity);
  const pad = (hi - lo || 1) * 0.15;
  const summary = data.map((d) => `${d.label}: ${formatNumber(d.value)} ${series.unit} (${d.flag})`).join("; ");
  return (
    <figure>
      <div className="h-48 w-full" aria-hidden="true">
        <ResponsiveContainer width="100%" height="100%">
          <LineChart data={data} margin={{ top: 8, right: 12, left: -12, bottom: 0 }}>
            <CartesianGrid strokeDasharray="3 3" stroke="var(--border)" />
            <XAxis dataKey="label" tick={{ fontSize: 11, fill: "var(--muted-foreground)" }} />
            <YAxis domain={[Math.max(0, lo - pad), hi + pad]} tick={{ fontSize: 11, fill: "var(--muted-foreground)" }} tickFormatter={(v: number) => formatNumber(v)} />
            {(series.ref_low !== null || series.ref_high !== null) && (
              <ReferenceArea
                y1={series.ref_low ?? Math.max(0, lo - pad)}
                y2={series.ref_high ?? hi + pad}
                fill="#10b981"
                fillOpacity={0.12}
              />
            )}
            <Tooltip
              contentStyle={{ background: "var(--card)", border: "1px solid var(--border)", borderRadius: 8 }}
              formatter={(v) => [`${formatNumber(Number(v))} ${series.unit}`, series.name]}
            />
            <Line
              type="monotone"
              dataKey="value"
              stroke="var(--primary)"
              strokeWidth={2}
              isAnimationActive={false}
              dot={(props) => {
                const { cx, cy, payload, index } = props as { cx: number; cy: number; payload: { flag: keyof typeof FLAG_COLOR }; index: number };
                return <Dot key={index} cx={cx} cy={cy} r={5} fill={FLAG_COLOR[payload.flag]} stroke="var(--card)" strokeWidth={2} />;
              }}
            />
          </LineChart>
        </ResponsiveContainer>
      </div>
      <figcaption className="sr-only">
        {series.name} over time: {summary}
      </figcaption>
    </figure>
  );
}
