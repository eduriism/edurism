/**
 * Pure layout logic for the result concept map (custom SVG, no React Flow).
 *
 * Layers run top-to-bottom: the concept that needs the most prerequisites
 * (the entry concept) sits at the top, foundations sit at the bottom. A layer
 * that has more concepts than fit side by side wraps into several rows, so the
 * map stays readable at 375px.
 */

export interface MapConcept {
  id: string;
  prereqs: readonly string[];
}

export interface LayoutNode {
  id: string;
  /** Prerequisite depth: 0 = no prerequisites inside the subgraph. */
  depth: number;
  /** Visual row index from the top (0 = top). */
  row: number;
  /** Centre of the node in SVG user units. */
  x: number;
  y: number;
}

export interface LayoutEdge {
  /** The prerequisite. */
  from: string;
  /** The concept that needs it. */
  to: string;
}

export interface MapLayout {
  nodes: LayoutNode[];
  edges: LayoutEdge[];
  width: number;
  height: number;
  nodeWidth: number;
  nodeHeight: number;
}

export interface LayoutOptions {
  /** Maximum nodes side by side before a layer wraps into another row. */
  maxPerRow?: number;
  nodeWidth?: number;
  nodeHeight?: number;
  gapX?: number;
  gapY?: number;
  padding?: number;
}

/**
 * The entry concept plus all its transitive prerequisites, in content order.
 * Unknown prerequisite ids are ignored.
 */
export function subgraphIds(concepts: readonly MapConcept[], entryConceptId: string): string[] {
  const byId = new Map(concepts.map((c) => [c.id, c]));
  const seen = new Set<string>();
  const stack = [entryConceptId];
  while (stack.length > 0) {
    const id = stack.pop();
    if (id === undefined || seen.has(id)) continue;
    const concept = byId.get(id);
    if (!concept) continue;
    seen.add(id);
    for (const p of concept.prereqs) stack.push(p);
  }
  return concepts.filter((c) => seen.has(c.id)).map((c) => c.id);
}

/**
 * Longest-path depth of every concept, counting only prerequisites inside
 * `concepts`. Cycles (which the content should never contain) are cut.
 */
export function computeDepths(concepts: readonly MapConcept[]): Map<string, number> {
  const byId = new Map(concepts.map((c) => [c.id, c]));
  const depth = new Map<string, number>();
  const visiting = new Set<string>();

  const visit = (id: string): number => {
    const known = depth.get(id);
    if (known !== undefined) return known;
    if (visiting.has(id)) return 0;
    visiting.add(id);
    const concept = byId.get(id);
    let d = 0;
    if (concept) {
      for (const p of concept.prereqs) {
        if (byId.has(p)) d = Math.max(d, visit(p) + 1);
      }
    }
    visiting.delete(id);
    depth.set(id, d);
    return d;
  };

  for (const c of concepts) visit(c.id);
  return depth;
}

/** Lay out `concepts` (already restricted to the subgraph you want to show). */
export function layoutConceptMap(
  concepts: readonly MapConcept[],
  options: LayoutOptions = {},
): MapLayout {
  const {
    maxPerRow = 4,
    nodeWidth = 150,
    nodeHeight = 64,
    gapX = 20,
    gapY = 48,
    padding = 12,
  } = options;
  const perRow = Math.max(1, Math.floor(maxPerRow));
  const ids = new Set(concepts.map((c) => c.id));
  const depths = computeDepths(concepts);
  const maxDepth = Math.max(0, ...depths.values());

  // Group by depth, keep content order inside a depth.
  const layers: string[][] = Array.from({ length: maxDepth + 1 }, () => []);
  for (const c of concepts) layers[depths.get(c.id) ?? 0]?.push(c.id);

  const edges: LayoutEdge[] = [];
  for (const c of concepts) {
    for (const p of c.prereqs) if (ids.has(p)) edges.push({ from: p, to: c.id });
  }

  // Top layer first (highest depth). One barycentre pass downwards keeps a
  // prerequisite close to the concepts that need it.
  const ordered: string[][] = [];
  const position = new Map<string, number>();
  const contentIndex = new Map(concepts.map((c, i) => [c.id, i]));
  for (let d = maxDepth; d >= 0; d--) {
    const layer = layers[d] ?? [];
    if (layer.length === 0) continue;
    const score = (id: string): number => {
      const parents = edges.filter((e) => e.from === id && position.has(e.to));
      if (parents.length === 0) return Number.POSITIVE_INFINITY;
      return parents.reduce((s, e) => s + (position.get(e.to) ?? 0), 0) / parents.length;
    };
    const sorted = [...layer].sort((a, b) => {
      const sa = score(a);
      const sb = score(b);
      if (sa !== sb) return sa < sb ? -1 : 1;
      return (contentIndex.get(a) ?? 0) - (contentIndex.get(b) ?? 0);
    });
    sorted.forEach((id, i) => position.set(id, i / Math.max(1, sorted.length - 1)));
    ordered.push(sorted);
  }

  const widest = Math.min(perRow, Math.max(1, ...ordered.map((l) => l.length)));
  const width = padding * 2 + widest * nodeWidth + (widest - 1) * gapX;

  const nodes: LayoutNode[] = [];
  let row = 0;
  for (const layer of ordered) {
    for (let start = 0; start < layer.length; start += perRow) {
      const chunk = layer.slice(start, start + perRow);
      const rowWidth = chunk.length * nodeWidth + (chunk.length - 1) * gapX;
      const left = (width - rowWidth) / 2;
      const y = padding + row * (nodeHeight + gapY) + nodeHeight / 2;
      chunk.forEach((id, i) => {
        nodes.push({
          id,
          depth: depths.get(id) ?? 0,
          row,
          x: left + i * (nodeWidth + gapX) + nodeWidth / 2,
          y,
        });
      });
      row++;
    }
  }
  const height = padding * 2 + row * nodeHeight + Math.max(0, row - 1) * gapY;

  return { nodes, edges, width, height, nodeWidth, nodeHeight };
}

/**
 * Greedy word wrap for SVG labels. Words are never cut: a word longer than `maxChars` gets a
 * line of its own. If more than `maxLines` lines are needed, the label ends after the last whole
 * word that fits, followed by "…" (the full name is shown in the details below the map).
 */
export function wrapLabel(text: string, maxChars: number, maxLines: number): string[] {
  const words = text.split(/\s+/).filter(Boolean);
  const lines: string[] = [];
  let current = '';
  for (const word of words) {
    if (!current) current = word;
    else if (current.length + 1 + word.length <= maxChars) current += ` ${word}`;
    else {
      lines.push(current);
      current = word;
    }
  }
  if (current) lines.push(current);
  if (lines.length <= maxLines) return lines;
  const kept = lines.slice(0, maxLines);
  kept[maxLines - 1] = `${kept[maxLines - 1] ?? ''}…`;
  return kept;
}

/**
 * What the learner's answers say about one concept.
 * `languageBadge`: some question of it was answered wrong in the class language and right in
 * the think language (the language, not the maths, got in the way there).
 */
export interface ConceptEvidence {
  right: number;
  wrong: number;
  languageBadge: boolean;
}

/** One recorded answer, as the session stores it. */
export interface AnswerLike {
  ask: { questionId: string; lang: 'class' | 'think' };
  correct: boolean;
}

/** Evidence per concept from the recorded answers. Concepts never asked are absent. */
export function evidenceFromAnswers(
  answers: readonly AnswerLike[],
  conceptOf: (questionId: string) => string | undefined,
): Map<string, ConceptEvidence> {
  const out = new Map<string, ConceptEvidence>();
  const classWrong = new Set<string>();
  const thinkRight = new Set<string>();
  for (const a of answers) {
    const concept = conceptOf(a.ask.questionId);
    if (concept === undefined) continue;
    const e = out.get(concept) ?? { right: 0, wrong: 0, languageBadge: false };
    if (a.correct) e.right++;
    else e.wrong++;
    out.set(concept, e);
    if (a.ask.lang === 'class' && !a.correct) classWrong.add(a.ask.questionId);
    if (a.ask.lang === 'think' && a.correct) thinkRight.add(a.ask.questionId);
  }
  for (const id of classWrong) {
    if (!thinkRight.has(id)) continue;
    const concept = conceptOf(id);
    const e = concept === undefined ? undefined : out.get(concept);
    if (e) e.languageBadge = true;
  }
  return out;
}

/**
 * Colour of a concept from the learner's actual answers (contract 7c.3):
 * - `correct` (green, ✓): asked, and every answer on it was right.
 * - `wrong` (red, ✗): at least one answer on it was wrong.
 * - `untested` (grey, dashed): not asked; anything shown about it is inferred.
 * The diagnosed gap (root) is marked separately, on top of this.
 */
export type ConceptStatus = 'correct' | 'wrong' | 'untested';

export function statusOf(evidence: ConceptEvidence | undefined): ConceptStatus {
  if (!evidence || evidence.right + evidence.wrong === 0) return 'untested';
  return evidence.wrong > 0 ? 'wrong' : 'correct';
}
