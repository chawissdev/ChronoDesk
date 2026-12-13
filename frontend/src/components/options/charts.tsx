// Small SVG charts rendered on the server: no chart library and no client
// JavaScript. Hovering a bar or point shows a native tooltip (<title>).

export const COLORS = {
  call: "#34d399", // emerald-400
  put: "#fb7185", // rose-400
  price: "#fbbf24", // amber-400
  maxPain: "#38bdf8", // sky-400
  grid: "rgba(255,255,255,0.08)",
  axis: "#71717a", // zinc-500
};

const W = 800;

function niceStep(range: number, count: number): number {
  const raw = range / count;
  const mag = 10 ** Math.floor(Math.log10(raw));
  const n = raw / mag;
  return (n <= 1 ? 1 : n <= 2 ? 2 : n <= 2.5 ? 2.5 : n <= 5 ? 5 : 10) * mag;
}

// Round axis values between min and max, about `count` of them.
export function ticks(min: number, max: number, count = 5): number[] {
  if (!(max > min)) [min, max] = [min - 1, max + 1];
  const step = niceStep(max - min, count);
  const out: number[] = [];
  for (let v = Math.ceil(min / step) * step; v <= max + step * 1e-9; v += step) {
    out.push(Number(v.toPrecision(12)));
  }
  return out;
}

const compact = new Intl.NumberFormat("en-US", { notation: "compact", maximumFractionDigits: 1 });
const whole = new Intl.NumberFormat("en-US", { maximumFractionDigits: 0 });

export function Legend({ items }: { items: { label: string; color: string; dashed?: boolean }[] }) {
  return (
    <div className="flex flex-wrap gap-x-4 gap-y-1 text-xs text-zinc-400">
      {items.map((i) => (
        <span key={i.label} className="flex items-center gap-1.5">
          <span
            className="inline-block h-0 w-4 border-t-2"
            style={{ borderColor: i.color, borderStyle: i.dashed ? "dashed" : "solid" }}
          />
          {i.label}
        </span>
      ))}
    </div>
  );
}

type StrikeBar = {
  strike: number;
  call_oi: number;
  put_oi: number;
  call_oi_change: number | null;
  put_oi_change: number | null;
};

// Calls rise above the middle line, puts hang below it, one slot per strike.
// Vertical lines mark the current price and max pain.
export function OiByStrikeChart({
  strikes,
  spot,
  maxPain,
  labels,
  fmtStrike,
}: {
  strikes: StrikeBar[];
  spot: number;
  maxPain: number | null;
  labels: { calls: string; puts: string; price: string; maxPain: string };
  fmtStrike: (n: number) => string;
}) {
  const H = 340;
  const m = { top: 14, right: 12, bottom: 30, left: 52 };
  const plotW = W - m.left - m.right;
  const half = (H - m.top - m.bottom) / 2;
  const mid = m.top + half;
  const n = strikes.length;
  const slot = plotW / n;
  const barW = Math.max(Math.min(slot * 0.7, 18), 1.5);
  const top = Math.max(...strikes.map((s) => Math.max(s.call_oi, s.put_oi)), 1);
  const yTicks = ticks(0, top, 3).filter((v) => v > 0);
  const y = (v: number) => (v / top) * half;
  const cx = (i: number) => m.left + slot * (i + 0.5);

  // Price between two strikes: place the line proportionally between their slots.
  const xOf = (price: number) => {
    if (price <= strikes[0].strike) return cx(0);
    for (let i = 1; i < n; i++) {
      const a = strikes[i - 1].strike;
      const b = strikes[i].strike;
      if (price <= b) return cx(i - 1) + ((price - a) / (b - a)) * slot;
    }
    return cx(n - 1);
  };
  const labelEvery = Math.ceil(n / 14);
  const change = (c: number | null) =>
    c === null || c === 0 ? "" : ` (${c > 0 ? "+" : ""}${whole.format(c)})`;

  const marks: { x: number; color: string; text: string; dashed: boolean }[] = [
    { x: xOf(spot), color: COLORS.price, text: `${labels.price} ${whole.format(spot)}`, dashed: false },
  ];
  if (maxPain !== null && maxPain >= strikes[0].strike && maxPain <= strikes[n - 1].strike) {
    marks.push({ x: xOf(maxPain), color: COLORS.maxPain, text: `${labels.maxPain} ${fmtStrike(maxPain)}`, dashed: true });
  }

  return (
    <svg viewBox={`0 0 ${W} ${H}`} className="h-auto w-full" role="img" aria-label={`${labels.calls} / ${labels.puts}`}>
      {yTicks.map((v) => (
        <g key={v} fontSize="10" fill={COLORS.axis}>
          <line x1={m.left} x2={W - m.right} y1={mid - y(v)} y2={mid - y(v)} stroke={COLORS.grid} />
          <line x1={m.left} x2={W - m.right} y1={mid + y(v)} y2={mid + y(v)} stroke={COLORS.grid} />
          <text x={m.left - 6} y={mid - y(v) + 3} textAnchor="end">{compact.format(v)}</text>
          <text x={m.left - 6} y={mid + y(v) + 3} textAnchor="end">{compact.format(v)}</text>
        </g>
      ))}

      {strikes.map((s, i) => (
        <g key={s.strike}>
          <title>
            {`${fmtStrike(s.strike)}\n${labels.calls}: ${whole.format(s.call_oi)} BTC${change(s.call_oi_change)}\n${labels.puts}: ${whole.format(s.put_oi)} BTC${change(s.put_oi_change)}`}
          </title>
          <rect x={cx(i) - slot / 2} y={m.top} width={slot} height={half * 2} fill="transparent" />
          <rect x={cx(i) - barW / 2} y={mid - y(s.call_oi)} width={barW} height={y(s.call_oi)} fill={COLORS.call} rx="1" />
          <rect x={cx(i) - barW / 2} y={mid} width={barW} height={y(s.put_oi)} fill={COLORS.put} rx="1" />
          {i % labelEvery === 0 && (
            <text x={cx(i)} y={H - m.bottom + 16} fontSize="10" fill={COLORS.axis} textAnchor="middle">
              {fmtStrike(s.strike)}
            </text>
          )}
        </g>
      ))}
      <line x1={m.left} x2={W - m.right} y1={mid} y2={mid} stroke={COLORS.axis} strokeWidth="0.5" />

      {marks.map((mk, i) => (
        <g key={mk.text} pointerEvents="none">
          <line
            x1={mk.x}
            x2={mk.x}
            y1={m.top}
            y2={H - m.bottom}
            stroke={mk.color}
            strokeWidth="1.5"
            strokeDasharray={mk.dashed ? "5 4" : undefined}
          />
          <text
            x={mk.x + (mk.x > W * 0.75 ? -5 : 5)}
            y={m.top + 10 + i * 14}
            fontSize="11"
            fill={mk.color}
            textAnchor={mk.x > W * 0.75 ? "end" : "start"}
          >
            {mk.text}
          </text>
        </g>
      ))}
    </svg>
  );
}

export type Series = {
  label: string;
  color: string;
  dashed?: boolean;
  points: { x: number; y: number | null; title: string }[];
};

// Line chart with numeric x (a strike, days or a timestamp) and one y axis.
export function LineChart({
  series,
  xFmt,
  yFmt,
  vLines = [],
  height = 230,
  yPad = 0.08,
}: {
  series: Series[];
  xFmt: (x: number) => string;
  yFmt: (y: number) => string;
  vLines?: { x: number; color: string; dashed?: boolean }[];
  height?: number;
  yPad?: number;
}) {
  const H = height;
  // Narrower canvas than the bar chart: these sit in half-width panels,
  // so the same font size reads at a similar size on screen.
  const LW = 520;
  const m = { top: 10, right: 14, bottom: 26, left: 52 };
  const pts = series.flatMap((s) => s.points.filter((p) => p.y !== null)) as {
    x: number;
    y: number;
  }[];
  const xs = pts.map((p) => p.x);
  const ys = pts.map((p) => p.y);
  let [x0, x1] = [Math.min(...xs), Math.max(...xs)];
  if (x0 === x1) [x0, x1] = [x0 - 1, x1 + 1];
  let [y0, y1] = [Math.min(...ys), Math.max(...ys)];
  const pad = (y1 - y0 || Math.abs(y1) || 1) * yPad;
  [y0, y1] = [y0 - pad, y1 + pad];
  const X = (x: number) => m.left + ((x - x0) / (x1 - x0)) * (LW - m.left - m.right);
  const Y = (y: number) => H - m.bottom - ((y - y0) / (y1 - y0)) * (H - m.top - m.bottom);
  const yTicks = ticks(y0, y1, 4).filter((v) => v >= y0 && v <= y1);

  // x labels: a few evenly spaced points across the range
  const xTickCount = Math.min(6, new Set(xs).size);
  const xTicks =
    xTickCount <= 1 ? [x0] : Array.from({ length: xTickCount }, (_, i) => x0 + ((x1 - x0) * i) / (xTickCount - 1));

  return (
    <svg viewBox={`0 0 ${LW} ${H}`} className="h-auto w-full" role="img" aria-label={series.map((s) => s.label).join(", ")}>
      {yTicks.map((v) => (
        <g key={v}>
          <line x1={m.left} x2={LW - m.right} y1={Y(v)} y2={Y(v)} stroke={COLORS.grid} />
          <text x={m.left - 6} y={Y(v) + 3} fontSize="10" fill={COLORS.axis} textAnchor="end">
            {yFmt(v)}
          </text>
        </g>
      ))}
      {xTicks.map((v, i) => (
        <text
          key={i}
          x={X(v)}
          y={H - m.bottom + 16}
          fontSize="10"
          fill={COLORS.axis}
          textAnchor={i === 0 ? "start" : i === xTicks.length - 1 ? "end" : "middle"}
        >
          {xFmt(v)}
        </text>
      ))}
      {vLines
        .filter((l) => l.x >= x0 && l.x <= x1)
        .map((l, i) => (
          <line
            key={i}
            x1={X(l.x)}
            x2={X(l.x)}
            y1={m.top}
            y2={H - m.bottom}
            stroke={l.color}
            strokeWidth="1.5"
            strokeDasharray={l.dashed ? "5 4" : undefined}
          />
        ))}
      {series.map((s) => {
        // break the line where a value is missing
        let d = "";
        let pen = false;
        for (const p of s.points) {
          if (p.y === null) {
            pen = false;
            continue;
          }
          d += `${pen ? "L" : "M"}${X(p.x).toFixed(1)},${Y(p.y).toFixed(1)}`;
          pen = true;
        }
        const r = s.points.length > 60 ? 1.5 : 3;
        return (
          <g key={s.label}>
            <path d={d} fill="none" stroke={s.color} strokeWidth="2" strokeDasharray={s.dashed ? "5 4" : undefined} />
            {s.points.map((p, i) =>
              p.y === null ? null : (
                <circle key={i} cx={X(p.x)} cy={Y(p.y)} r={r} fill={s.color}>
                  <title>{p.title}</title>
                </circle>
              ),
            )}
          </g>
        );
      })}
    </svg>
  );
}
