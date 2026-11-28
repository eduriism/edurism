import { useEffect, useId, useMemo, useRef, useState } from 'react';
import { layoutConceptMap, wrapLabel, type MapConcept } from '../conceptMapLayout';

export interface HeatmapNode extends MapConcept {
  /** Already localised display name. */
  name: string;
  /** Learners whose next step starts at this concept. */
  count: number;
}

export interface ClassHeatmapLabels {
  /** Caption of the data table (also the accessible name of the picture's text alternative). */
  tableCaption: string;
  concept: string;
  learners: string;
  share: string;
  legendNone: string;
  legendMany: string;
  percent: (percent: number) => string;
}

export interface ClassHeatmapProps {
  nodes: readonly HeatmapNode[];
  total: number;
  labels: ClassHeatmapLabels;
  dir?: 'ltr' | 'rtl';
}

const NODE_W = 150;
const NODE_H = 64;
/** Max fill opacity, low enough that dark text stays readable on the tint. */
const MAX_OPACITY = 0.3;
const MIN_OPACITY = 0.06;

function perRowFor(width: number): number {
  if (width < 480) return 2;
  if (width < 768) return 3;
  return 5;
}

function opacityFor(count: number, max: number): number {
  if (count <= 0 || max <= 0) return 0;
  return MIN_OPACITY + (MAX_OPACITY - MIN_OPACITY) * (count / max);
}

/**
 * Concept map coloured by how many learners' next step starts at each concept.
 * The picture is decorative for assistive tech; the table below carries the same data.
 */
export function ClassHeatmap({ nodes, total, labels, dir = 'ltr' }: ClassHeatmapProps) {
  const containerRef = useRef<HTMLDivElement>(null);
  const [width, setWidth] = useState(1024);
  const uid = useId();
  const arrowId = `${uid}-arrow`;

  useEffect(() => {
    const el = containerRef.current;
    if (!el) return;
    const measure = () => {
      setWidth(el.clientWidth || 1024);
    };
    measure();
    if (typeof ResizeObserver === 'undefined') return;
    const ro = new ResizeObserver(measure);
    ro.observe(el);
    return () => {
      ro.disconnect();
    };
  }, []);

  const layout = useMemo(
    () =>
      layoutConceptMap(nodes, {
        maxPerRow: perRowFor(width),
        nodeWidth: NODE_W,
        nodeHeight: NODE_H,
      }),
    [nodes, width],
  );
  const pos = useMemo(() => new Map(layout.nodes.map((n) => [n.id, n])), [layout]);
  const byId = useMemo(() => new Map(nodes.map((n) => [n.id, n])), [nodes]);
  const max = Math.max(0, ...nodes.map((n) => n.count));
  const pct = (count: number) => labels.percent(total > 0 ? Math.round((count / total) * 100) : 0);

  // Table: most learners first, then top of the map first (like the picture).
  const rows = [...layout.nodes].sort((a, b) => {
    const ca = byId.get(a.id)?.count ?? 0;
    const cb = byId.get(b.id)?.count ?? 0;
    return cb - ca || a.row - b.row || a.x - b.x;
  });

  return (
    <div className="flex flex-col gap-4">
      <figure className="w-full">
        <div ref={containerRef} className="w-full">
          <svg
            viewBox={`0 0 ${layout.width} ${layout.height}`}
            width="100%"
            style={{ maxWidth: layout.width }}
            className="mx-auto block h-auto"
            aria-hidden="true"
            focusable="false"
            data-testid="class-heatmap-svg"
          >
            <defs>
              <marker
                id={arrowId}
                viewBox="0 0 10 10"
                refX="9"
                refY="5"
                markerWidth="7"
                markerHeight="7"
                orient="auto-start-reverse"
              >
                <path d="M0,0 L10,5 L0,10 z" className="fill-navy/50" />
              </marker>
            </defs>
            <g>
              {layout.edges.map((e) => {
                const from = pos.get(e.from);
                const to = pos.get(e.to);
                if (!from || !to) return null;
                const y1 = from.y - NODE_H / 2;
                const y2 = to.y + NODE_H / 2 + 2;
                const my = (y1 + y2) / 2;
                return (
                  <path
                    key={`${e.from}->${e.to}`}
                    d={`M${from.x},${y1} C${from.x},${my} ${to.x},${my} ${to.x},${y2}`}
                    className="fill-none stroke-navy/40"
                    strokeWidth={1.5}
                    markerEnd={`url(#${arrowId})`}
                  />
                );
              })}
            </g>
            <g>
              {layout.nodes.map((n) => {
                const node = byId.get(n.id);
                const count = node?.count ?? 0;
                const lines = wrapLabel(node?.name ?? n.id, 17, 3);
                const lineH = 16;
                const firstY = n.y - ((lines.length - 1) * lineH) / 2;
                const x = n.x - NODE_W / 2;
                const y = n.y - NODE_H / 2;
                return (
                  <g key={n.id} data-concept={n.id} data-count={count}>
                    <rect
                      x={x}
                      y={y}
                      width={NODE_W}
                      height={NODE_H}
                      rx={12}
                      className="fill-surface-raised"
                    />
                    <rect
                      x={x}
                      y={y}
                      width={NODE_W}
                      height={NODE_H}
                      rx={12}
                      className="fill-navy"
                      fillOpacity={opacityFor(count, max)}
                    />
                    <rect
                      x={x}
                      y={y}
                      width={NODE_W}
                      height={NODE_H}
                      rx={12}
                      className={
                        count === max && count > 0
                          ? 'fill-none stroke-navy'
                          : 'fill-none stroke-navy/25'
                      }
                      strokeWidth={count === max && count > 0 ? 2.5 : 1.5}
                    />
                    {count > 0 && (
                      <g transform={`translate(${x + NODE_W - 4}, ${y + 4})`}>
                        <circle r={13} className="fill-navy" />
                        <text
                          textAnchor="middle"
                          dominantBaseline="central"
                          className="fill-surface-raised text-[13px] font-bold"
                        >
                          {count}
                        </text>
                      </g>
                    )}
                    <text
                      textAnchor="middle"
                      direction={dir}
                      className="fill-navy text-[14px]"
                      fontWeight={count > 0 ? 700 : 500}
                    >
                      {lines.map((line, i) => (
                        <tspan key={i} x={n.x} y={firstY + i * lineH} dominantBaseline="central">
                          {line}
                        </tspan>
                      ))}
                    </text>
                  </g>
                );
              })}
            </g>
          </svg>
        </div>
        <figcaption
          className="mt-3 flex flex-wrap items-center justify-center gap-x-3 gap-y-2 text-sm text-navy"
          dir={dir}
        >
          <span>{labels.legendNone}</span>
          <span
            aria-hidden="true"
            className="inline-flex overflow-hidden rounded border border-navy"
          >
            {[0, 0.25, 0.5, 0.75, 1].map((r) => (
              <span
                key={r}
                className="inline-block h-4 w-6 bg-navy"
                style={{ opacity: r === 0 ? 0 : MIN_OPACITY + (MAX_OPACITY - MIN_OPACITY) * r }}
              />
            ))}
          </span>
          <span>{labels.legendMany}</span>
        </figcaption>
      </figure>

      <div className="overflow-x-auto">
        <table className="w-full border-collapse text-start text-base" dir={dir}>
          <caption className="mb-2 text-start text-base font-semibold text-navy">
            {labels.tableCaption}
          </caption>
          <thead>
            <tr className="border-b-2 border-mist">
              <th scope="col" className="py-2 pe-3 text-start font-semibold">
                {labels.concept}
              </th>
              <th scope="col" className="py-2 pe-3 text-end font-semibold">
                {labels.learners}
              </th>
              <th scope="col" className="py-2 text-end font-semibold">
                {labels.share}
              </th>
            </tr>
          </thead>
          <tbody>
            {rows.map((n) => {
              const node = byId.get(n.id);
              const count = node?.count ?? 0;
              return (
                <tr key={n.id} className="border-b border-mist" data-concept={n.id}>
                  <th scope="row" className="py-2 pe-3 text-start font-normal">
                    {node?.name ?? n.id}
                  </th>
                  <td className="py-2 pe-3 text-end tabular-nums">{count}</td>
                  <td className="py-2 text-end tabular-nums">{pct(count)}</td>
                </tr>
              );
            })}
          </tbody>
        </table>
      </div>
    </div>
  );
}

export default ClassHeatmap;
