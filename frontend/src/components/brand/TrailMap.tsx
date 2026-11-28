// The landing hero picture: a small concept map, as on the brand banner. The failed exercise
// sits at the top; the trail walks down the prerequisites and stops at the found node.
// It draws itself once on load (CSS only, off with prefers-reduced-motion).

export interface TrailMapLabels {
  failedCaption: string;
  found: string;
  top: string;
  second: string;
  third: string;
  gap: string;
  /** Text alternative for the whole picture. */
  description: string;
}

type NodeKey = 'der' | 'fun' | 'pow' | 'equ' | 'neg' | 'rat' | 'fra';

// Geometry from branding/banner.py, scaled into a 460×640 box.
const NODES: Record<NodeKey, [number, number]> = {
  der: [150, 86],
  fun: [50, 210],
  pow: [250, 210],
  equ: [150, 334],
  neg: [50, 458],
  rat: [280, 458],
  fra: [150, 566],
};
const EDGES: [NodeKey, NodeKey][] = [
  ['der', 'fun'],
  ['fun', 'equ'],
  ['equ', 'neg'],
  ['equ', 'rat'],
  ['rat', 'fra'],
];
const TRAIL: [NodeKey, NodeKey][] = [
  ['der', 'pow'],
  ['pow', 'equ'],
  ['equ', 'fra'],
];

const len = (a: NodeKey, b: NodeKey) => {
  const [x1, y1] = NODES[a];
  const [x2, y2] = NODES[b];
  return Math.hypot(x2 - x1, y2 - y1);
};

export function TrailMap({ labels, className }: { labels: TrailMapLabels; className?: string }) {
  const [fx, fy] = NODES.fra;
  // The pill grows with its label (about 10.6 units per glyph at 18 px) but stays inside the viewBox.
  const pillW = Math.min(
    460 - (fx + 38) - 4,
    Math.max(170, Math.round(labels.found.length * 10.6 + 40)),
  );
  const label = (key: NodeKey, text: string, opts: { delay: number; big?: boolean }) => {
    const [x, y] = NODES[key];
    return (
      <text
        x={x + (opts.big ? 40 : 28)}
        y={y + (opts.big ? 9 : 8)}
        className="trail-fade fill-cloud"
        style={{ animationDelay: `${opts.delay}ms` }}
        fontSize={opts.big ? 28 : 23}
        fontWeight={opts.big ? 600 : 500}
      >
        {text}
      </text>
    );
  };

  return (
    <figure className={className}>
      <svg
        viewBox="0 0 460 640"
        role="img"
        aria-label={labels.description}
        className="trail-map block h-full w-full overflow-visible"
        style={{ fontFamily: 'inherit' }}
      >
        {/* Faint background edges: the rest of the map. */}
        {EDGES.map(([a, b]) => (
          <line
            key={`${a}-${b}`}
            x1={NODES[a][0]}
            y1={NODES[a][1]}
            x2={NODES[b][0]}
            y2={NODES[b][1]}
            className="stroke-cloud"
            strokeWidth={2.5}
            strokeLinecap="round"
            opacity={0.22}
          />
        ))}
        {(['fun', 'neg', 'rat'] as const).map((k) => (
          <circle
            key={k}
            cx={NODES[k][0]}
            cy={NODES[k][1]}
            r={8}
            className="fill-cloud"
            opacity={0.35}
          />
        ))}

        {/* The trail, drawn segment by segment. */}
        {TRAIL.map(([a, b], i) => {
          const l = len(a, b);
          return (
            <line
              key={`${a}-${b}`}
              x1={NODES[a][0]}
              y1={NODES[a][1]}
              x2={NODES[b][0]}
              y2={NODES[b][1]}
              className="trail-draw stroke-cloud"
              strokeWidth={5}
              strokeLinecap="round"
              style={{
                strokeDasharray: l,
                ['--trail-len' as string]: `${l}`,
                animationDelay: `${400 + i * 450}ms`,
              }}
            />
          );
        })}

        {/* Failed exercise (top) */}
        <circle
          cx={NODES.der[0]}
          cy={NODES.der[1]}
          r={13}
          className="fill-navy stroke-cloud"
          strokeWidth={5}
        />
        <text x={NODES.der[0] + 28} y={NODES.der[1] - 26} className="fill-navy-tint" fontSize={18}>
          {labels.failedCaption}
        </text>
        {label('der', labels.top, { delay: 0 })}

        <circle
          cx={NODES.pow[0]}
          cy={NODES.pow[1]}
          r={11}
          className="trail-fade fill-cloud"
          style={{ animationDelay: '700ms' }}
        />
        {label('pow', labels.second, { delay: 750 })}
        <circle
          cx={NODES.equ[0]}
          cy={NODES.equ[1]}
          r={11}
          className="trail-fade fill-cloud"
          style={{ animationDelay: '1150ms' }}
        />
        {label('equ', labels.third, { delay: 1200 })}

        {/* The found node */}
        <g
          className="trail-found"
          style={{ animationDelay: '1700ms', transformOrigin: `${fx}px ${fy}px` }}
        >
          <circle cx={fx} cy={fy} r={34} className="fill-lime" opacity={0.2} />
          <circle cx={fx} cy={fy} r={20} className="fill-lime" />
          <circle cx={fx} cy={fy} r={8.4} className="fill-navy" />
        </g>
        {label('fra', labels.gap, { delay: 1800, big: true })}
        <g className="trail-fade" style={{ animationDelay: '2100ms' }}>
          <rect x={fx + 38} y={fy + 26} width={pillW} height={38} rx={19} className="fill-lime" />
          <text
            x={fx + 38 + pillW / 2}
            y={fy + 51}
            textAnchor="middle"
            fontSize={18}
            fontWeight={600}
            className="fill-navy"
          >
            {labels.found}
          </text>
        </g>
      </svg>
    </figure>
  );
}
