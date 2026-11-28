import { useEffect, useId, useMemo, useReducer, useRef, useState } from 'react';
import type { PointerEvent as ReactPointerEvent } from 'react';
import type { ConceptMapLabels, ConceptMapNode } from './ConceptMap';
import { statusOf, wrapLabel, type ConceptStatus } from './conceptMapLayout';
import {
  cellAt,
  createWorld,
  dragTo,
  grab,
  PULL_IN,
  release,
  resizeWorld,
  settle,
  step,
  STEP,
  type CellWorld,
} from './conceptCellsSim';

export interface ConceptCellsLabels extends ConceptMapLabels {
  pause: string;
  play: string;
  /** Hint that cells can be dragged. */
  drag: string;
}

export interface CellNode extends ConceptMapNode {
  /** Topic id; must be one of `topics`. */
  topic: string;
}

export interface CellTopic {
  id: string;
  /** Localised topic name, shown on top of the bubble. */
  name: string;
  /** Palette slot 1–7 (`--color-topic-N`). */
  color: number;
}

export interface ConceptCellsProps {
  concepts: readonly CellNode[];
  topics: readonly CellTopic[];
  rootId: string | null;
  mastered: readonly string[];
  labels: ConceptCellsLabels;
  dir?: 'ltr' | 'rtl';
  /** Fixed seed so the picture is the same every time for the same result. */
  seed?: number;
}

/** Full class names per palette slot, so Tailwind sees them. */
const TOPIC_CLASS: Record<number, { bubble: string; ink: string; cell: string; dashed: string }> = {
  1: {
    bubble: 'fill-topic-1/8 stroke-topic-1/60',
    ink: 'fill-topic-1',
    cell: 'fill-topic-1/20 stroke-topic-1',
    dashed: 'stroke-topic-1/60',
  },
  2: {
    bubble: 'fill-topic-2/8 stroke-topic-2/60',
    ink: 'fill-topic-2',
    cell: 'fill-topic-2/20 stroke-topic-2',
    dashed: 'stroke-topic-2/60',
  },
  3: {
    bubble: 'fill-topic-3/8 stroke-topic-3/60',
    ink: 'fill-topic-3',
    cell: 'fill-topic-3/20 stroke-topic-3',
    dashed: 'stroke-topic-3/60',
  },
  4: {
    bubble: 'fill-topic-4/8 stroke-topic-4/60',
    ink: 'fill-topic-4',
    cell: 'fill-topic-4/20 stroke-topic-4',
    dashed: 'stroke-topic-4/60',
  },
  5: {
    bubble: 'fill-topic-5/8 stroke-topic-5/60',
    ink: 'fill-topic-5',
    cell: 'fill-topic-5/20 stroke-topic-5',
    dashed: 'stroke-topic-5/60',
  },
  6: {
    bubble: 'fill-topic-6/8 stroke-topic-6/60',
    ink: 'fill-topic-6',
    cell: 'fill-topic-6/20 stroke-topic-6',
    dashed: 'stroke-topic-6/60',
  },
  7: {
    bubble: 'fill-topic-7/8 stroke-topic-7/60',
    ink: 'fill-topic-7',
    cell: 'fill-topic-7/20 stroke-topic-7',
    dashed: 'stroke-topic-7/60',
  },
};

const LABEL_CHARS = 16;
const LABEL_LINES = 2;
const LINE_H = 14;
/** Average glyph width of the 12px title font, generous so titles don't touch. */
const CHAR_W = 6.6;

/** Narrow screens get a taller canvas and smaller cells. */
function heightFor(width: number): number {
  if (width < 600) return Math.round(Math.min(760, Math.max(420, width * 1.6)));
  return Math.round(Math.min(620, Math.max(420, width * 0.68)));
}

function scaleFor(width: number): number {
  return width < 600 ? 0.8 : 1;
}

function prefersReducedMotion(): boolean {
  if (typeof window === 'undefined' || typeof window.matchMedia !== 'function') return true;
  return window.matchMedia('(prefers-reduced-motion: reduce)').matches;
}

/**
 * "Floating" concept view: every topic is a bubble; what the learner has grasped
 * is pulled into its topic's bubble, what isn't grasped yet floats free.
 */
export function ConceptCells({
  concepts,
  topics,
  rootId,
  mastered,
  labels,
  dir = 'ltr',
  seed = 7,
}: ConceptCellsProps) {
  const containerRef = useRef<HTMLDivElement>(null);
  const svgRef = useRef<SVGSVGElement>(null);
  const [width, setWidth] = useState(0);
  const [reduced] = useState(prefersReducedMotion);
  const [playing, setPlaying] = useState(!reduced);
  const [dragging, setDragging] = useState(false);
  const [world, setWorld] = useState<CellWorld | null>(null);
  const [, redraw] = useReducer((n: number) => n + 1, 0);
  const uid = useId();
  const titleId = `${uid}-title`;

  const masteredSet = useMemo(() => new Set(mastered), [mastered]);
  const byId = useMemo(() => new Map(concepts.map((c) => [c.id, c])), [concepts]);
  const topicById = useMemo(() => new Map(topics.map((t) => [t.id, t])), [topics]);
  const height = heightFor(width || 720);

  useEffect(() => {
    const el = containerRef.current;
    if (!el) return;
    const measure = () => {
      setWidth(el.clientWidth || 720);
    };
    measure();
    if (typeof ResizeObserver === 'undefined') return;
    const ro = new ResizeObserver(measure);
    ro.observe(el);
    return () => {
      ro.disconnect();
    };
  }, []);

  // New world when the result changes (settled at once for reduced motion);
  // a width change only rescales the existing one.
  const built = useRef<{ key: readonly unknown[]; world: CellWorld } | null>(null);
  useEffect(() => {
    if (!width) return;
    const h = heightFor(width);
    const key = [concepts, rootId, masteredSet, seed] as const;
    const prev = built.current;
    if (prev && prev.key.every((k, i) => k === key[i])) {
      if (prev.world.width !== width) {
        resizeWorld(prev.world, width, h);
        if (reduced) settle(prev.world, 2);
        redraw();
      }
      return;
    }
    const next = createWorld(concepts, rootId, masteredSet, {
      width,
      height: h,
      seed,
      scale: scaleFor(width),
      labelSize: (id) => {
        const lines = wrapLabel(byId.get(id)?.name ?? id, LABEL_CHARS, LABEL_LINES);
        return {
          w: Math.max(...lines.map((l) => l.length)) * CHAR_W,
          h: lines.length * LINE_H,
        };
      },
    });
    if (reduced) settle(next);
    built.current = { key, world: next };
    setWorld(next);
  }, [concepts, byId, rootId, masteredSet, seed, reduced, width]);

  // Animation loop: runs while playing, or while a cell is being dragged.
  const running = !reduced && (playing || dragging);
  useEffect(() => {
    if (!running || !world) return;
    let raf = 0;
    let last = performance.now();
    let acc = 0;
    const tick = (now: number) => {
      acc += Math.min(0.1, (now - last) / 1000);
      last = now;
      while (acc >= STEP) {
        step(world);
        acc -= STEP;
      }
      redraw();
      raf = requestAnimationFrame(tick);
    };
    raf = requestAnimationFrame(tick);
    return () => {
      cancelAnimationFrame(raf);
    };
  }, [running, world]);

  /** Pointer position in SVG user units. */
  const toSvg = (e: ReactPointerEvent): { x: number; y: number } | null => {
    const svg = svgRef.current;
    const ctm = svg?.getScreenCTM();
    if (!svg || !ctm) return null;
    const p = new DOMPoint(e.clientX, e.clientY).matrixTransform(ctm.inverse());
    return { x: p.x, y: p.y };
  };

  const onPointerDown = (e: ReactPointerEvent<SVGSVGElement>) => {
    if (reduced || !world) return;
    const p = toSvg(e);
    if (!p) return;
    const i = cellAt(world, p.x, p.y);
    if (i < 0) return;
    e.currentTarget.setPointerCapture(e.pointerId);
    grab(world, i);
    setDragging(true);
  };
  const onPointerMove = (e: ReactPointerEvent<SVGSVGElement>) => {
    if (!world || world.drag < 0) return;
    const p = toSvg(e);
    if (p) dragTo(world, p.x, p.y);
  };
  const onPointerUp = () => {
    if (!world || world.drag < 0) return;
    release(world);
    setDragging(false);
  };

  // Links fade in while the learnt cells are pulled together.
  const formed = world ? Math.min(1, Math.max(0, world.time / PULL_IN - 0.3) / 0.7) : 0;
  const statusLabel: Record<ConceptStatus, string> = {
    root: labels.root,
    mastered: labels.mastered,
    open: labels.open,
  };
  const colorOf = (topicId: string) =>
    TOPIC_CLASS[topicById.get(topicId)?.color ?? 7] ?? TOPIC_CLASS[7];

  return (
    <figure className="w-full">
      <div ref={containerRef} className="relative w-full">
        <svg
          ref={svgRef}
          viewBox={`0 0 ${width || 720} ${height}`}
          width="100%"
          className={`block h-auto touch-none rounded-lg bg-surface select-none ${
            reduced ? '' : dragging ? 'cursor-grabbing' : 'cursor-grab'
          }`}
          aria-hidden="true"
          focusable="false"
          data-testid="concept-cells-svg"
          onPointerDown={onPointerDown}
          onPointerMove={onPointerMove}
          onPointerUp={onPointerUp}
          onPointerCancel={onPointerUp}
        >
          <defs>
            <pattern id={`${uid}-grid`} width="28" height="28" patternUnits="userSpaceOnUse">
              <path d="M28,0 L0,0 0,28" className="fill-none stroke-line" strokeWidth={1} />
            </pattern>
          </defs>
          <rect width="100%" height="100%" fill={`url(#${uid}-grid)`} />

          {/* Topic bubbles with their titles on top. */}
          {world?.bubbles.map((b) => {
            const topic = topicById.get(b.topic);
            const cls = colorOf(b.topic);
            return (
              <g key={b.topic} data-testid="topic-bubble" data-topic={b.topic}>
                <circle cx={b.x} cy={b.y} r={b.r} className={cls?.bubble} strokeWidth={2.5} />
                <text
                  x={b.x}
                  y={b.y - b.r - 8}
                  textAnchor="middle"
                  direction={dir}
                  className={`text-[15px] font-bold ${cls?.ink ?? ''}`}
                  paintOrder="stroke"
                  stroke="var(--color-surface)"
                  strokeWidth={4}
                  strokeLinejoin="round"
                >
                  {topic?.name ?? b.topic}
                </text>
              </g>
            );
          })}

          {world?.links.map(([a, b]) => {
            const ca = world.cells[a];
            const cb = world.cells[b];
            if (!ca || !cb) return null;
            const topic = byId.get(ca.id)?.topic ?? '';
            return (
              <line
                key={`${ca.id}-${cb.id}`}
                x1={ca.x}
                y1={ca.y}
                x2={cb.x}
                y2={cb.y}
                className={colorOf(topic)?.dashed}
                strokeWidth={3}
                strokeLinecap="round"
                opacity={formed}
                data-testid="concept-link"
              />
            );
          })}

          {world?.cells.map((c, i) => {
            const node = byId.get(c.id);
            const cls = colorOf(node?.topic ?? '');
            const lines = wrapLabel(node?.name ?? c.id, LABEL_CHARS, LABEL_LINES);
            const bottomY = c.y - c.r - 6;
            const held = world.drag === i;
            let circleClass: string;
            if (c.status === 'root') circleClass = 'fill-warn/25 stroke-warn';
            else if (c.learnt) circleClass = cls?.cell ?? '';
            else circleClass = `fill-surface-raised ${cls?.dashed ?? ''}`;
            return (
              <g key={c.id} data-concept={c.id} data-status={c.status}>
                {c.status === 'root' && running ? (
                  <circle cx={c.x} cy={c.y} r={c.r} className="fill-none stroke-warn/60">
                    <animate
                      attributeName="r"
                      values={`${c.r};${c.r + 12};${c.r}`}
                      dur="2.4s"
                      repeatCount="indefinite"
                    />
                    <animate
                      attributeName="opacity"
                      values="0.9;0;0.9"
                      dur="2.4s"
                      repeatCount="indefinite"
                    />
                  </circle>
                ) : null}
                <circle cx={c.x} cy={c.y} r={c.r} className="fill-surface-raised" />
                <circle
                  cx={c.x}
                  cy={c.y}
                  r={held ? c.r + 3 : c.r}
                  className={circleClass}
                  strokeWidth={c.status === 'root' ? 3 : 2}
                  strokeDasharray={c.status === 'open' ? '4 3' : undefined}
                />
                {c.status !== 'open' ? (
                  <text
                    x={c.x}
                    y={c.y}
                    textAnchor="middle"
                    dominantBaseline="central"
                    className={`text-[14px] font-bold ${c.status === 'root' ? 'fill-warn' : (cls?.ink ?? '')}`}
                  >
                    {c.status === 'root' ? '!' : '✓'}
                  </text>
                ) : null}
                <text
                  textAnchor="middle"
                  direction={dir}
                  className="fill-ink text-[12px]"
                  fontWeight={c.status === 'root' ? 700 : 500}
                  paintOrder="stroke"
                  stroke="var(--color-surface)"
                  strokeWidth={3}
                  strokeLinejoin="round"
                >
                  {lines.map((line, k) => (
                    <tspan key={k} x={c.x} y={bottomY - (lines.length - 1 - k) * LINE_H}>
                      {line}
                    </tspan>
                  ))}
                </text>
              </g>
            );
          })}
        </svg>

        {!reduced ? (
          <div className="absolute end-2 bottom-2 flex items-center gap-3">
            <span className="hidden text-xs text-ink-muted sm:inline">{labels.drag}</span>
            <button
              type="button"
              onClick={() => {
                setPlaying((p) => !p);
              }}
              aria-pressed={!playing}
              className="rounded-lg border-2 border-line bg-surface-raised px-3 py-1 text-sm font-medium text-ink hover:bg-surface"
            >
              {playing ? labels.pause : labels.play}
            </button>
          </div>
        ) : null}
      </div>

      <figcaption
        className="mt-3 flex flex-wrap justify-center gap-x-5 gap-y-2 text-sm text-ink"
        dir={dir}
      >
        <span id={titleId} className="sr-only">
          {labels.title}
        </span>
        <span className="inline-flex items-center gap-2">
          <span
            aria-hidden="true"
            className="inline-block size-4 rounded-full border-2 border-warn bg-warn/25"
          />
          {labels.root}
        </span>
        <span className="inline-flex items-center gap-2">
          <span
            aria-hidden="true"
            className="inline-flex size-4 items-center justify-center rounded-full border-2 border-ink/60 bg-ink/10 text-[10px] font-bold"
          >
            ✓
          </span>
          {labels.mastered}
        </span>
        <span className="inline-flex items-center gap-2">
          <span
            aria-hidden="true"
            className="inline-block size-4 rounded-full border-2 border-dashed border-ink/40 bg-surface"
          />
          {labels.open}
        </span>
      </figcaption>

      <ul className="sr-only" aria-labelledby={titleId} dir={dir}>
        {concepts.map((concept) => {
          const status = statusOf(concept.id, rootId, masteredSet);
          const topic = topicById.get(concept.topic)?.name;
          const needs = concept.prereqs
            .map((p) => byId.get(p)?.name)
            .filter((x): x is string => x !== undefined);
          return (
            <li key={concept.id}>
              {topic ? `${topic}: ` : ''}
              {concept.name}: {statusLabel[status]}
              {needs.length > 0 ? `. ${labels.needs(needs.join(', '))}` : ''}
            </li>
          );
        })}
      </ul>
    </figure>
  );
}

export default ConceptCells;
