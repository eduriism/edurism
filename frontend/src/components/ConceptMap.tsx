import { useEffect, useId, useMemo, useRef, useState } from 'react';
import {
  layoutConceptMap,
  statusOf,
  wrapLabel,
  type ConceptEvidence,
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
  /** Answered, every answer right (✓). */
  correct: string;
  /** At least one answer wrong (✗). */
  wrong: string;
  /** Not asked: inferred from the other answers. */
  untested: string;
  /** The diagnosed gap: "Your next step". */
  root: string;
  /** Language badge: wrong in the class language, right in the think language. */
  language: string;
  /** "needs: {list}" style prefix for the text alternative; gets the names joined. */
  needs: (names: string) => string;
}

export interface ConceptMapProps {
  /** The concepts to show (usually the entry concept and its prerequisites). */
  concepts: readonly ConceptMapNode[];
  /** The gap found by the diagnosis, or null. */
  rootId: string | null;
  /** What the learner's answers say per concept (see `evidenceFromAnswers`). */
  evidence: ReadonlyMap<string, ConceptEvidence>;
  labels: ConceptMapLabels;
  /** Text direction of the concept names (math-free plain text). */
  dir?: 'ltr' | 'rtl';
  /**
   * Called when a node is clicked (mouse/touch). Keyboard and screen-reader users reach the same
   * details through the page's concept list; the picture itself is hidden from them.
   */
  onSelect?: (id: string) => void;
}

const NODE_W = 160;
const NODE_H = 84;
const LABEL_CHARS = 19;
const LABEL_LINES = 4;

function perRowFor(width: number): number {
  if (width < 480) return 2;
  if (width < 768) return 3;
  return 5;
}

const NODE_CLASS: Record<ConceptStatus, string> = {
  correct: 'fill-success/15 stroke-success',
  wrong: 'fill-gap/15 stroke-gap',
  untested: 'fill-surface stroke-ink/40',
};
const ICON: Record<ConceptStatus, string> = { correct: '✓', wrong: '✗', untested: '?' };
const ICON_CLASS: Record<ConceptStatus, string> = {
  correct: 'fill-success',
  wrong: 'fill-gap',
  untested: 'fill-ink-muted',
};
const SWATCH_CLASS: Record<ConceptStatus, string> = {
  correct: 'border border-success bg-success/15 text-success',
  wrong: 'border border-gap bg-gap/15 text-gap',
  untested: 'border border-dashed border-ink/60 bg-surface text-ink-muted',
};
const STATUSES: readonly ConceptStatus[] = ['correct', 'wrong', 'untested'];
/** Dashes for concepts no question was asked about. */
const DASH = '6 4';
/** Marker of the diagnosed gap (plus the "Your next step" text in legend and list). */
const ROOT_MARK = '▶';
/** Language badge text: the same in every language, explained in the legend. */
const LANGUAGE_BADGE = 'Aa';

/** Custom SVG prerequisite map with a screen-reader list alternative. */
export function ConceptMap({
  concepts,
  rootId,
  evidence,
  labels,
  dir = 'ltr',
  onSelect,
}: ConceptMapProps) {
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

  const layout = useMemo(
    () =>
      layoutConceptMap(concepts, {
        maxPerRow: perRowFor(width),
        nodeWidth: NODE_W,
        nodeHeight: NODE_H,
        padding: 20,
      }),
    [concepts, width],
  );
  const pos = useMemo(() => new Map(layout.nodes.map((n) => [n.id, n])), [layout]);
  const byId = useMemo(() => new Map(concepts.map((c) => [c.id, c])), [concepts]);
  const statusLabel: Record<ConceptStatus, string> = {
    correct: labels.correct,
    wrong: labels.wrong,
    untested: labels.untested,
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
              <path d="M0,0 L10,5 L0,10 z" className="fill-ink/50" />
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
                  className="fill-none stroke-ink/40"
                  strokeWidth={1.5}
                  markerEnd={`url(#${arrowId})`}
                />
              );
            })}
          </g>
          <g>
            {layout.nodes.map((n) => {
              const ev = evidence.get(n.id);
              const st = statusOf(ev);
              const isRoot = n.id === rootId;
              const name = byId.get(n.id)?.name ?? n.id;
              const lines = wrapLabel(name, LABEL_CHARS, LABEL_LINES);
              const lineH = 15;
              const firstY = n.y - ((lines.length - 1) * lineH) / 2;
              const left = n.x - NODE_W / 2;
              const top = n.y - NODE_H / 2;
              return (
                <g
                  key={n.id}
                  data-status={st}
                  data-root={isRoot ? 'true' : undefined}
                  data-language={ev?.languageBadge ? 'true' : undefined}
                  data-concept={n.id}
                  onClick={
                    onSelect
                      ? () => {
                          onSelect(n.id);
                        }
                      : undefined
                  }
                  className={onSelect ? 'cursor-pointer' : undefined}
                >
                  <title>{name}</title>
                  {isRoot ? (
                    <rect
                      x={left - 6}
                      y={top - 6}
                      width={NODE_W + 12}
                      height={NODE_H + 12}
                      rx={16}
                      className="fill-none stroke-primary-strong"
                      strokeWidth={3}
                    />
                  ) : null}
                  {/* Opaque base so edges passing behind a node don't show through the tint. */}
                  <rect
                    x={left}
                    y={top}
                    width={NODE_W}
                    height={NODE_H}
                    rx={12}
                    className="fill-surface-raised"
                  />
                  <rect
                    x={left}
                    y={top}
                    width={NODE_W}
                    height={NODE_H}
                    rx={12}
                    className={NODE_CLASS[st]}
                    strokeWidth={isRoot ? 2.5 : 1.5}
                    strokeDasharray={st === 'untested' ? DASH : undefined}
                  />
                  <g transform={`translate(${left + NODE_W - 4}, ${top + 4})`}>
                    <circle r={11} className={ICON_CLASS[st]} />
                    <text
                      textAnchor="middle"
                      dominantBaseline="central"
                      className="fill-surface-raised text-[13px] font-bold"
                    >
                      {ICON[st]}
                    </text>
                  </g>
                  {isRoot ? (
                    <g transform={`translate(${left + 4}, ${top + 4})`} data-testid="root-mark">
                      <circle r={11} className="fill-primary-strong" />
                      <text
                        textAnchor="middle"
                        dominantBaseline="central"
                        className="fill-surface-raised text-[11px] font-bold"
                      >
                        {ROOT_MARK}
                      </text>
                    </g>
                  ) : null}
                  {ev?.languageBadge ? (
                    <g
                      transform={`translate(${left + NODE_W / 2 - 15}, ${top + NODE_H - 9})`}
                      data-testid="language-badge"
                    >
                      <rect width={30} height={18} rx={9} className="fill-primary" />
                      <text
                        x={15}
                        y={9}
                        textAnchor="middle"
                        dominantBaseline="central"
                        className="fill-surface-raised text-[11px] font-bold"
                      >
                        {LANGUAGE_BADGE}
                      </text>
                    </g>
                  ) : null}
                  <text
                    textAnchor="middle"
                    direction={dir}
                    className="fill-ink text-[13px]"
                    fontWeight={isRoot ? 700 : 500}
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
        className="mt-3 flex flex-wrap justify-center gap-x-5 gap-y-2 text-sm text-ink"
        dir={dir}
      >
        <span id={titleId} className="sr-only">
          {labels.title}
        </span>
        {STATUSES.map((st) => (
          <span key={st} className="inline-flex items-center gap-2" data-legend={st}>
            <span
              aria-hidden="true"
              className={`inline-flex size-5 items-center justify-center rounded text-xs font-bold ${SWATCH_CLASS[st]}`}
            >
              {ICON[st]}
            </span>
            {statusLabel[st]}
          </span>
        ))}
        <span className="inline-flex items-center gap-2" data-legend="root">
          <span
            aria-hidden="true"
            className="inline-flex size-5 items-center justify-center rounded-full bg-primary-strong text-[10px] font-bold text-surface-raised"
          >
            {ROOT_MARK}
          </span>
          {labels.root}
        </span>
        <span className="inline-flex items-center gap-2" data-legend="language">
          <span
            aria-hidden="true"
            className="inline-flex h-[18px] items-center rounded-full bg-primary px-1.5 text-[11px] font-bold text-surface-raised"
          >
            {LANGUAGE_BADGE}
          </span>
          {labels.language}
        </span>
      </figcaption>

      <ul className="sr-only" aria-labelledby={titleId} dir={dir}>
        {listOrder.map((n) => {
          const concept = byId.get(n.id);
          const ev = evidence.get(n.id);
          const needs = (concept?.prereqs ?? [])
            .map((p) => byId.get(p)?.name)
            .filter((x): x is string => x !== undefined);
          const parts = [
            `${concept?.name ?? n.id}: ${statusLabel[statusOf(ev)]}`,
            ...(n.id === rootId ? [labels.root] : []),
            ...(ev?.languageBadge ? [labels.language] : []),
            ...(needs.length > 0 ? [labels.needs(needs.join(', '))] : []),
          ];
          return <li key={n.id}>{parts.join('. ')}</li>;
        })}
      </ul>
    </figure>
  );
}

export default ConceptMap;
