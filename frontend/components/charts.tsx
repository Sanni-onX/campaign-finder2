"use client";

/**
 * Dashboard charts. Both compare a single measure across categories, so each
 * uses one sequential hue (blue) rather than a categorical palette; the ROI
 * chart is ordinal (poor -> excellent) and steps the same blue ramp.
 * Single series => no legend box; per-mark tooltips carry the values.
 */
import {
  Bar,
  BarChart,
  CartesianGrid,
  Cell,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import { TYPE_LABELS } from "@/lib/types";

const AXIS_TICK = { fill: "var(--text-muted)", fontSize: 12 };
const LABEL_TICK = { fill: "var(--text-secondary)", fontSize: 12 };

function VizTooltip({
  active,
  payload,
  label,
}: {
  active?: boolean;
  payload?: Array<{ value: number }>;
  label?: string;
}) {
  if (!active || !payload?.length) return null;
  return (
    <div className="viz-tooltip">
      {/* value leads, label follows */}
      <span className="font-semibold">{payload[0].value.toLocaleString()}</span>{" "}
      <span style={{ color: "var(--text-secondary)" }}>{label}</span>
    </div>
  );
}

export function CampaignsByTypeChart({ data }: { data: Record<string, number> }) {
  const rows = Object.entries(data)
    .map(([slug, count]) => ({ name: TYPE_LABELS[slug] ?? slug, count }))
    .sort((a, b) => b.count - a.count)
    .slice(0, 10);
  if (rows.length === 0) return <Empty />;

  return (
    <ResponsiveContainer width="100%" height={Math.max(rows.length * 34 + 30, 120)}>
      <BarChart data={rows} layout="vertical" margin={{ top: 4, right: 40, bottom: 0, left: 8 }}>
        <CartesianGrid horizontal={false} stroke="var(--grid)" strokeWidth={1} />
        <XAxis type="number" tick={AXIS_TICK} axisLine={{ stroke: "var(--baseline)" }} tickLine={false} allowDecimals={false} />
        <YAxis type="category" dataKey="name" width={150} tick={LABEL_TICK} axisLine={false} tickLine={false} />
        <Tooltip content={<VizTooltip />} cursor={{ fill: "var(--grid)", opacity: 0.4 }} />
        {/* 18px bars, 4px rounded data-end, square at the baseline */}
        <Bar dataKey="count" fill="var(--series-1)" barSize={18} radius={[0, 4, 4, 0]} />
      </BarChart>
    </ResponsiveContainer>
  );
}

const RATING_ORDER = ["poor", "average", "good", "excellent"] as const;
const RATING_COLORS = ["var(--ord-1)", "var(--ord-2)", "var(--ord-3)", "var(--ord-4)"];

export function RatingChart({ data }: { data: Record<string, number> }) {
  const rows = RATING_ORDER.map((rating, i) => ({
    name: rating.charAt(0).toUpperCase() + rating.slice(1),
    count: data[rating] ?? 0,
    fill: RATING_COLORS[i],
  }));
  if (rows.every((r) => r.count === 0)) return <Empty />;

  return (
    <ResponsiveContainer width="100%" height={200}>
      <BarChart data={rows} margin={{ top: 8, right: 8, bottom: 0, left: 8 }}>
        <CartesianGrid vertical={false} stroke="var(--grid)" strokeWidth={1} />
        <XAxis dataKey="name" tick={LABEL_TICK} axisLine={{ stroke: "var(--baseline)" }} tickLine={false} />
        <YAxis tick={AXIS_TICK} axisLine={false} tickLine={false} width={36} allowDecimals={false} />
        <Tooltip content={<VizTooltip />} cursor={{ fill: "var(--grid)", opacity: 0.4 }} />
        <Bar dataKey="count" barSize={24} radius={[4, 4, 0, 0]}>
          {rows.map((row) => (
            <Cell key={row.name} fill={row.fill} />
          ))}
        </Bar>
      </BarChart>
    </ResponsiveContainer>
  );
}

function Empty() {
  return (
    <div className="flex h-40 items-center justify-center text-sm text-muted">
      No data yet — the crawler is still gathering campaigns.
    </div>
  );
}
