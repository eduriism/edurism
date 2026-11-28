import { useEffect, useId, useMemo, useRef, useState } from 'react';
import {
  layoutConceptMap,
  statusOf,
  wrapLabel,
  type ConceptStatus,
  type MapConcept,
} from './conceptMapLayout';

export interface ConceptMapNode extends MapConcept {
  /** Already localised display name. */
  name: string;
}

export interface ConceptMapLabels {
  /** Accessible name of the whole map. */
  title: string;
  root: string;
  mastered: string;
  open: string;
  /** "needs: {list}" style prefix for the text alternative; gets the names joined. */
  needs: (names: string) => string;
}

export interface ConceptMapProps {
  /** The concepts to show (usually the entry concept and its prerequisites). */
  concepts: readonly ConceptMapNode[];
  rootId: string | null;
  mastered: readonly string[];
  labels: ConceptMapLabels;
  /** Text direction of the concept names (math-free plain text). */
  dir?: 'ltr' | 'rtl';
}

const NODE_W = 150;
const NODE_H = 64;

function perRowFor(width: number): number {
  if (width < 480) return 2;
  if (width < 768) return 3;
  return 5;
}

const NODE_CLASS: Record<ConceptStatus, string> = {
  root: 'fill-navy stroke-navy',
  mastered: 'fill-mist stroke-mist',
  open: 'fill-white stroke-slate/50',
};
const TEXT_CLASS: Record<ConceptStatus, string> = {
  root: 'fill-cloud',
  mastered: 'fill-navy',
  open: 'fill-navy',
};

/** Custom SVG prerequisite map with a screen-reader list alternative. */
export function ConceptMap({ concepts, rootId, mastered, labels, dir = 'ltr' }: ConceptMapProps) {
  const containerRef = useRef<HTMLDivElement>(null);
  const [width, setWidth] = useState(1024);
  const uid = useId();
  const arrowId = `${uid}-arrow`;
  const titleId = `${uid}-title`;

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

  const masteredSet = useMemo(() => new Set(mastered), [mastered]);
  const layout = useMemo(
    () =>
      layoutConceptMap(concepts, {
        maxPerRow: perRowFor(width),
        nodeWidth: NODE_W,
        nodeHeight: NODE_H,
      }),
    [concepts, width],
  );
  const pos = useMemo(() => new Map(layout.nodes.map((n) => [n.id, n])), [layout]);
  const byId = useMemo(() => new Map(concepts.map((c) => [c.id, c])), [concepts]);
  const statusLabel: Record<ConceptStatus, string> = {
    root: labels.root,
    mastered: labels.mastered,
    open: labels.open,
  };

  // Text alternative: top layer first, like the picture.
  const listOrder = [...layout.nodes].sort((a, b) => a.row - b.row || a.x - b.x);

  return (
    <figure className="w-full">
      <div ref={containerRef} className="w-full">
        <svg
          viewBox={`0 0 ${layout.width} ${layout.height}`}
          width="100%"
          style={{ maxWidth: layout.width }}
          className="mx-auto block h-auto"
          aria-hidden="true"
          focusable="false"
          data-testid="concept-map-svg"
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
              <path d="M0,0 L10,5 L0,10 z" className="fill-slate" />
            </marker>
          </defs>
          <g>
            {layout.edges.map((e) => {
              const from = pos.get(e.from);
              const to = pos.get(e.to);
              if (!from || !to) return null;
              const x1 = from.x;
              const y1 = from.y - NODE_H / 2;
              const x2 = to.x;
              const y2 = to.y + NODE_H / 2 + 2;
              const my = (y1 + y2) / 2;
              return (
                <path
                  key={`${e.from}->${e.to}`}
                  d={`M${x1},${y1} C${x1},${my} ${x2},${my} ${x2},${y2}`}
                  className="fill-none stroke-slate/60"
                  strokeWidth={1.5}
                  markerEnd={`url(#${arrowId})`}
                />
              );
            })}
          </g>
          <g>
            {layout.nodes.map((n) => {
              const status = statusOf(n.id, rootId, masteredSet);
              const name = byId.get(n.id)?.name ?? n.id;
              const lines = wrapLabel(name, 17, 3);
              const lineH = 16;
              const firstY = n.y - ((lines.length - 1) * lineH) / 2;
              return (
                <g key={n.id} data-status={status} data-concept={n.id}>
                  {/* Opaque base so edges passing behind a node don't show through the tint. */}
                  <rect
                    x={n.x - NODE_W / 2}
                    y={n.y - NODE_H / 2}
                    width={NODE_W}
                    height={NODE_H}
                    rx={12}
                    className="fill-surface-raised"
                  />
                  <rect
                    x={n.x - NODE_W / 2}
                    y={n.y - NODE_H / 2}
                    width={NODE_W}
                    height={NODE_H}
                    rx={12}
                    className={NODE_CLASS[status]}
                    strokeWidth={status === 'root' ? 3 : 1.5}
                    strokeDasharray={status === 'open' ? '5 4' : undefined}
                  />
                  {status !== 'open' && (
                    <g transform={`translate(${n.x + NODE_W / 2 - 4}, ${n.y - NODE_H / 2 + 4})`}>
                      {status === 'root' ? (
                        <>
                          <circle r={11} className="fill-navy stroke-white" strokeWidth={2} />
                          <circle r={4.5} className="fill-lime" />
                        </>
                      ) : (
                        <>
                          <circle r={11} className="fill-white stroke-navy" strokeWidth={1.5} />
                          <path
                            d="M-4.5 0.5 L-1.2 3.6 L4.6 -3"
                            className="fill-none stroke-navy"
                            strokeWidth={2.2}
                            strokeLinecap="round"
                            strokeLinejoin="round"
                          />
                        </>
                      )}
                    </g>
                  )}
                  <text
                    textAnchor="middle"
                    direction={dir}
                    className={`${TEXT_CLASS[status]} text-[14px]`}
                    fontWeight={status === 'root' ? 600 : 400}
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
        className="mt-4 flex flex-wrap justify-center gap-x-5 gap-y-2 text-sm text-navy"
        dir={dir}
      >
        <span id={titleId} className="sr-only">
          {labels.title}
        </span>
        <span className="inline-flex items-center gap-2">
          <span aria-hidden="true" className="found-node size-4" />
          {labels.root}
        </span>
        <span className="inline-flex items-center gap-2">
          <span aria-hidden="true" className="inline-block size-4 rounded bg-mist" />
          {labels.mastered}
        </span>
        <span className="inline-flex items-center gap-2">
          <span
            aria-hidden="true"
            className="inline-block size-4 rounded border border-dashed border-slate bg-white"
          />
          {labels.open}
        </span>
      </figcaption>

      <ul className="sr-only" aria-labelledby={titleId} dir={dir}>
        {listOrder.map((n) => {
          const concept = byId.get(n.id);
          const status = statusOf(n.id, rootId, masteredSet);
          const needs = (concept?.prereqs ?? [])
            .map((p) => byId.get(p)?.name)
            .filter((x): x is string => x !== undefined);
          return (
            <li key={n.id}>
              {concept?.name ?? n.id}: {statusLabel[status]}
              {needs.length > 0 ? `. ${labels.needs(needs.join(', '))}` : ''}
            </li>
          );
        })}
      </ul>
    </figure>
  );
}

export default ConceptMap;
