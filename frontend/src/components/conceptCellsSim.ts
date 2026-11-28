/**
 * Pure physics for the "floating" concept view (agar.io-like).
 *
 * Every general topic is a big bubble. Concepts the learner has grasped are
 * pulled into their topic's bubble by its gravity. Concepts not grasped yet
 * float freely and are pushed off every bubble, so they never connect. The
 * root ("your next step") hovers at the edge of its own topic's bubble.
 * Cells can be dragged; on release the same forces take over again.
 *
 * Deterministic for a given seed, so tests and reduced-motion renders are stable.
 */
import { mulberry32 } from '../engine/rng';
import { statusOf, type ConceptStatus, type MapConcept } from './conceptMapLayout';

export interface CellConcept extends MapConcept {
  /** General topic id; concepts with the same topic share a bubble. */
  topic: string;
}

export interface Cell {
  id: string;
  status: ConceptStatus;
  /** Index into `bubbles` (the concept's topic). */
  bubble: number;
  learnt: boolean;
  r: number;
  /** Half the width the cell and its title take up. */
  hw: number;
  /** Height of the title above the circle (including the gap). */
  lh: number;
  x: number;
  y: number;
  vx: number;
  vy: number;
  heading: number;
}

export interface Bubble {
  topic: string;
  x: number;
  y: number;
  r: number;
  /** Learnt cells inside this bubble. */
  members: number[];
}

export interface CellWorld {
  width: number;
  height: number;
  cells: Cell[];
  bubbles: Bubble[];
  /** Index pairs of learnt cells in the same bubble joined by a prerequisite edge. */
  links: [number, number][];
  time: number;
  /** Index of the cell being dragged, or -1. */
  drag: number;
  rand: () => number;
}

export const CELL_RADIUS: Record<ConceptStatus, number> = { root: 24, mastered: 19, open: 16 };
const GAP_SAME_BUBBLE = 6;
const GAP = 14;
/** Room between bubbles so free cells can float through. */
const BUBBLE_GAP = 64;
/** Space for the topic title above a bubble. */
export const BUBBLE_TITLE = 26;
/** Half the width kept free for a topic title. */
const TITLE_HALF_W = 60;
/** Seconds until learnt cells are fully pulled in. */
export const PULL_IN = 1.4;
export const STEP = 1 / 60;

export interface LabelSize {
  w: number;
  h: number;
}

export interface WorldOptions {
  width: number;
  height: number;
  seed?: number;
  /** Multiplies the cell radii (smaller cells on narrow screens). */
  scale?: number;
  /** Size of each concept's title in px; defaults to a two-line, 100px title. */
  labelSize?: (id: string) => LabelSize;
}

const DEFAULT_LABEL: LabelSize = { w: 100, h: 28 };

/** Vertical centre and half height of a cell's footprint (title on top, circle below). */
function box(c: Cell): { cy: number; hh: number } {
  const top = c.y - c.r - c.lh;
  const bottom = c.y + c.r;
  return { cy: (top + bottom) / 2, hh: (bottom - top) / 2 };
}

/** Rough radius of a cell's footprint. */
export function reach(c: Cell): number {
  return Math.max(c.hw, c.r + c.lh / 2);
}

/** Vector from a bubble's centre to a cell's footprint centre. */
function toBubble(c: Cell, b: Bubble): { dx: number; dy: number; d: number } {
  const dx = c.x - b.x;
  const dy = box(c).cy - b.y;
  return { dx, dy, d: Math.hypot(dx, dy) || 0.001 };
}

/** Place the bubbles: spread in topic order, then relaxed so they don't overlap. */
function layoutBubbles(bubbles: Bubble[], width: number, height: number) {
  const n = bubbles.length;
  const cx = width / 2;
  const cy = height / 2 + BUBBLE_TITLE / 2;
  // Topic order runs around an ellipse, starting on the left.
  bubbles.forEach((b, i) => {
    if (n === 1) {
      b.x = cx;
      b.y = cy;
      return;
    }
    const a = Math.PI + (i / n) * Math.PI * 2;
    b.x = cx + width * 0.3 * Math.cos(a);
    b.y = cy + height * 0.26 * Math.sin(a);
  });
  for (let it = 0; it < 400; it++) {
    for (const b of bubbles) {
      b.x += (cx - b.x) * 0.01;
      b.y += (cy - b.y) * 0.01;
    }
    for (let i = 0; i < n; i++) {
      for (let j = i + 1; j < n; j++) {
        const a = bubbles[i];
        const b = bubbles[j];
        if (!a || !b) continue;
        const dx = b.x - a.x;
        const dy = b.y - a.y;
        const d = Math.hypot(dx, dy) || 0.001;
        const min = a.r + b.r + BUBBLE_GAP;
        if (d >= min) continue;
        const s = (min - d) / 2;
        a.x -= (dx / d) * s;
        a.y -= (dy / d) * s;
        b.x += (dx / d) * s;
        b.y += (dy / d) * s;
      }
    }
    for (const b of bubbles) {
      b.x = Math.min(width - b.r - 4, Math.max(b.r + 4, b.x));
      b.y = Math.min(height - b.r - 4, Math.max(b.r + BUBBLE_TITLE + 4, b.y));
    }
  }
}

export function createWorld(
  concepts: readonly CellConcept[],
  rootId: string | null,
  mastered: ReadonlySet<string>,
  { width, height, seed = 7, scale = 1, labelSize = () => DEFAULT_LABEL }: WorldOptions,
): CellWorld {
  const rand = mulberry32(seed);

  // One bubble per topic, in the order topics first appear in the content.
  const topicIndex = new Map<string, number>();
  for (const c of concepts) if (!topicIndex.has(c.topic)) topicIndex.set(c.topic, topicIndex.size);
  const bubbles: Bubble[] = [...topicIndex.keys()].map((topic) => ({
    topic,
    x: 0,
    y: 0,
    r: 0,
    members: [],
  }));

  const cells: Cell[] = concepts.map((c, i) => {
    const status = statusOf(c.id, rootId, mastered);
    const r = CELL_RADIUS[status] * scale;
    const label = labelSize(c.id);
    const hw = Math.max(r, label.w / 2);
    const lh = label.h + 6;
    const bubble = topicIndex.get(c.topic) ?? 0;
    const learnt = status === 'mastered';
    if (learnt) bubbles[bubble]?.members.push(i);
    return {
      id: c.id,
      status,
      bubble,
      learnt,
      r,
      hw,
      lh,
      x: hw + rand() * Math.max(1, width - 2 * hw),
      y: r + lh + rand() * Math.max(1, height - 2 * r - lh),
      vx: 0,
      vy: 0,
      heading: rand() * Math.PI * 2,
    };
  });

  // Bubble size grows with what's inside; an empty bubble still shows as a place to go.
  const base = 52 * scale;
  for (const b of bubbles) {
    let area = 0;
    for (const k of b.members) {
      const c = cells[k];
      if (c) area += (2 * c.hw + GAP_SAME_BUBBLE) * (2 * c.r + c.lh + GAP_SAME_BUBBLE);
    }
    b.r = Math.max(base, Math.sqrt(area / (Math.PI * 0.5)));
  }
  // Shrink the bubbles a little if they would crowd out the free cells.
  const used = bubbles.reduce((s, b) => s + Math.PI * (b.r + BUBBLE_GAP / 2) ** 2, 0);
  const room = 0.55 * width * height;
  if (used > room) {
    const f = Math.sqrt(room / used);
    for (const b of bubbles) b.r *= f;
  }
  layoutBubbles(bubbles, width, height);

  const index = new Map(cells.map((c, i) => [c.id, i]));
  const links: [number, number][] = [];
  for (const c of concepts) {
    const i = index.get(c.id);
    const ci = i === undefined ? undefined : cells[i];
    if (i === undefined || !ci?.learnt) continue;
    for (const p of c.prereqs) {
      const j = index.get(p);
      const cj = j === undefined ? undefined : cells[j];
      if (j !== undefined && cj?.learnt && cj.bubble === ci.bubble) links.push([j, i]);
    }
  }

  return { width, height, cells, bubbles, links, time: 0, drag: -1, rand };
}

/** Advance the world by one fixed step. */
export function step(world: CellWorld, dt = STEP) {
  const { cells, bubbles, links, width, height, rand } = world;
  const pull = Math.min(1, world.time / PULL_IN);
  const ease = pull * pull * (3 - 2 * pull);
  const fx = new Float64Array(cells.length);
  const fy = new Float64Array(cells.length);
  const push = (i: number, x: number, y: number) => {
    fx[i] = (fx[i] ?? 0) + x;
    fy[i] = (fy[i] ?? 0) + y;
  };

  cells.forEach((c, i) => {
    if (i === world.drag) return;
    const own = bubbles[c.bubble];
    if (c.learnt) {
      // Gravity of the topic bubble.
      if (own) {
        const { dx, dy } = toBubble(c, own);
        push(i, -6 * ease * dx, -6 * ease * dy);
      }
      return;
    }
    // Free cells wander.
    c.heading += (rand() - 0.5) * 0.5;
    const wander = c.status === 'root' ? 12 : 24;
    push(i, wander * Math.cos(c.heading), wander * Math.sin(c.heading));
    push(i, 0.1 * (width / 2 - c.x), 0.1 * (height / 2 - c.y));

    // Pushed off every bubble: not connected (yet).
    for (const b of bubbles) {
      const { dx, dy, d } = toBubble(c, b);
      const edge = b.r + reach(c) + 6;
      if (d < edge + 24) {
        const closeness = 1 - (d - edge) / 24;
        const shove = 300 * ease * Math.min(2.5, closeness + 0.2);
        push(i, (dx / d) * shove, (dy / d) * shove);
      }
    }
    // The next step hovers at the edge of its own topic.
    if (c.status === 'root' && own) {
      const { dx, dy, d } = toBubble(c, own);
      const gap = d - (own.r + reach(c) + 6);
      if (gap > 4) {
        const k = 1.8 * ease * Math.min(gap, 140);
        push(i, (-dx / d) * k, (-dy / d) * k);
      }
    }
  });

  // Springs keep related concepts in a bubble side by side.
  for (const [a, b] of links) {
    const ca = cells[a];
    const cb = cells[b];
    if (!ca || !cb) continue;
    const dx = cb.x - ca.x;
    const dy = cb.y - ca.y;
    const d = Math.hypot(dx, dy) || 0.001;
    const f = 2 * ease * (d - (ca.r + cb.r + 30));
    push(a, (dx / d) * f, (dy / d) * f);
    push(b, -(dx / d) * f, -(dy / d) * f);
  }

  // Integrate (semi-implicit Euler with damping).
  const damping = Math.pow(0.08, dt);
  cells.forEach((c, i) => {
    if (i === world.drag) {
      c.vx = 0;
      c.vy = 0;
      return;
    }
    c.vx = (c.vx + (fx[i] ?? 0) * dt) * damping;
    c.vy = (c.vy + (fy[i] ?? 0) * dt) * damping;
    c.x += c.vx * dt;
    c.y += c.vy * dt;
  });

  // Collisions between footprints, so titles never overlap. A dragged cell doesn't move.
  const ghost = world.time < PULL_IN;
  for (let pass = 0; pass < 4; pass++) {
    for (let i = 0; i < cells.length; i++) {
      for (let j = i + 1; j < cells.length; j++) {
        const a = cells[i];
        const b = cells[j];
        if (!a || !b) continue;
        const together = a.learnt && b.learnt && a.bubble === b.bubble;
        // While learnt cells are pulled in they pass through everything else.
        if (!together && (a.learnt || b.learnt) && ghost) continue;
        const gap = together ? GAP_SAME_BUBBLE : GAP;
        const ba = box(a);
        const bb = box(b);
        const dx = b.x - a.x;
        const dy = bb.cy - ba.cy;
        const ox = a.hw + b.hw + gap - Math.abs(dx);
        const oy = ba.hh + bb.hh + gap - Math.abs(dy);
        if (ox <= 0 || oy <= 0) continue;
        const wa = i === world.drag ? 0 : j === world.drag ? 1 : 0.5;
        const wb = 1 - wa;
        if (ox < oy) {
          const s = (dx === 0 ? (i % 2 ? 1 : -1) : Math.sign(dx)) * ox;
          a.x -= s * wa;
          b.x += s * wb;
        } else {
          const s = (dy === 0 ? (i % 2 ? 1 : -1) : Math.sign(dy)) * oy;
          a.y -= s * wa;
          b.y += s * wb;
        }
      }
    }
  }

  // Bubble walls: learnt cells stay inside their bubble, free cells stay outside all.
  cells.forEach((c, i) => {
    if (i === world.drag) return;
    if (c.learnt) {
      const own = bubbles[c.bubble];
      if (!own || ghost) return;
      const { dx, dy, d } = toBubble(c, own);
      const max = Math.max(0, own.r - reach(c) * 0.8);
      if (d > max) {
        c.x -= (dx / d) * (d - max);
        c.y -= (dy / d) * (d - max);
      }
      return;
    }
    for (const b of bubbles) {
      const { dx, dy, d } = toBubble(c, b);
      const min = b.r + reach(c) * 0.7;
      if (d < min) {
        const s = 0.2 * ease * (min - d);
        c.x += (dx / d) * s;
        c.y += (dy / d) * s;
      }
      // Keep the topic title above the bubble readable: slide sideways off it.
      const fp = box(c);
      const ox = TITLE_HALF_W + c.hw - Math.abs(c.x - b.x);
      const titleBottom = b.y - b.r;
      const titleTop = titleBottom - BUBBLE_TITLE;
      const oy = Math.min(fp.cy + fp.hh - titleTop, titleBottom - (fp.cy - fp.hh));
      if (ox > 0 && oy > 0) c.x += (c.x >= b.x ? 1 : -1) * 0.3 * ease * ox;
    }
  });

  // Canvas walls (the title sits above the cell and is wider than it).
  for (const c of cells) {
    const left = c.hw + 4;
    const right = width - c.hw - 4;
    const top = c.r + c.lh + 4;
    const bottom = height - c.r - 4;
    if (c.x < left) {
      c.x = left;
      c.vx = Math.abs(c.vx);
      c.heading = Math.PI - c.heading;
    } else if (c.x > right) {
      c.x = right;
      c.vx = -Math.abs(c.vx);
      c.heading = Math.PI - c.heading;
    }
    if (c.y < top) {
      c.y = top;
      c.vy = Math.abs(c.vy);
      c.heading = -c.heading;
    } else if (c.y > bottom) {
      c.y = bottom;
      c.vy = -Math.abs(c.vy);
      c.heading = -c.heading;
    }
  }

  world.time += dt;
}

/** Run `seconds` of simulation at once (reduced motion, tests). */
export function settle(world: CellWorld, seconds = 8) {
  const n = Math.ceil(seconds / STEP);
  for (let i = 0; i < n; i++) step(world);
}

/** Start dragging cell `index`. */
export function grab(world: CellWorld, index: number) {
  if (world.cells[index]) world.drag = index;
}

/** Move the dragged cell so its circle centre is at (x, y). */
export function dragTo(world: CellWorld, x: number, y: number) {
  const c = world.cells[world.drag];
  if (!c) return;
  c.x = Math.min(world.width - c.r, Math.max(c.r, x));
  c.y = Math.min(world.height - c.r, Math.max(c.r, y));
}

export function release(world: CellWorld) {
  world.drag = -1;
}

/** Index of the cell whose circle contains (x, y), topmost first, or -1. */
export function cellAt(world: CellWorld, x: number, y: number): number {
  for (let i = world.cells.length - 1; i >= 0; i--) {
    const c = world.cells[i];
    if (c && Math.hypot(c.x - x, c.y - y) <= c.r + 6) return i;
  }
  return -1;
}

/** Change the canvas size, scaling cells and bubbles. */
export function resizeWorld(world: CellWorld, width: number, height: number) {
  const sx = width / world.width;
  const sy = height / world.height;
  for (const c of world.cells) {
    c.x *= sx;
    c.y *= sy;
  }
  layoutBubbles(world.bubbles, width, height);
  world.width = width;
  world.height = height;
}
