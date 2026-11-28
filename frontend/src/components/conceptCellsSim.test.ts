import { describe, expect, it } from 'vitest';
import content from '../../../content/content.json';
import { topicOf } from '../content/topics';
import { subgraphIds, type MapConcept } from './conceptMapLayout';
import {
  cellAt,
  createWorld,
  dragTo,
  grab,
  release,
  resizeWorld,
  settle,
  type Bubble,
  type Cell,
  type CellConcept,
} from './conceptCellsSim';

const all: MapConcept[] = (content as { concepts: MapConcept[] }).concepts;
const inMap = new Set(subgraphIds(all, 'deriv_quotient'));
const concepts: CellConcept[] = all
  .filter((c) => inMap.has(c.id))
  .map((c) => ({ ...c, topic: topicOf(c.id) }));

const mastered = new Set([
  'int_mul',
  'frac_concept',
  'frac_equiv',
  'frac_add',
  'deriv_sum',
  'deriv_product',
  'deriv_concept',
]);

const dist = (c: Cell, b: Bubble) => Math.hypot(c.x - b.x, c.y - b.y);

const settled = () => {
  const world = createWorld(concepts, 'var_expr', mastered, { width: 900, height: 620 });
  settle(world, 10);
  return world;
};

describe('cell world', () => {
  it('makes one bubble per topic, in topic order', () => {
    const world = settled();
    expect(world.bubbles.map((b) => b.topic)).toEqual([
      'numbers',
      'fractions',
      'algebra',
      'functions',
      'derivatives',
    ]);
  });

  it('pulls learnt concepts into their topic bubble and keeps the rest outside', () => {
    const world = settled();
    for (const c of world.cells) {
      world.bubbles.forEach((b, i) => {
        if (c.learnt && c.bubble === i) expect(dist(c, b)).toBeLessThan(b.r);
        else expect(dist(c, b)).toBeGreaterThan(b.r);
      });
    }
  });

  it('grows a bubble with what is learnt in it', () => {
    const world = settled();
    const r = (topic: string) => world.bubbles.find((b) => b.topic === topic)?.r ?? 0;
    expect(r('fractions')).toBeGreaterThan(r('algebra'));
  });

  it('only links learnt concepts of the same topic', () => {
    const world = settled();
    expect(world.links.length).toBeGreaterThan(0);
    for (const [a, b] of world.links) {
      expect(world.cells[a]?.learnt).toBe(true);
      expect(world.cells[b]?.learnt).toBe(true);
      expect(world.cells[a]?.bubble).toBe(world.cells[b]?.bubble);
    }
  });

  it('keeps every cell inside the canvas', () => {
    const world = settled();
    for (const c of world.cells) {
      expect(c.x - c.r).toBeGreaterThanOrEqual(0);
      expect(c.x + c.r).toBeLessThanOrEqual(world.width);
      expect(c.y - c.r).toBeGreaterThanOrEqual(0);
      expect(c.y + c.r).toBeLessThanOrEqual(world.height);
    }
  });

  it('is deterministic for a seed', () => {
    const a = settled().cells.map((c) => [c.x, c.y]);
    const b = settled().cells.map((c) => [c.x, c.y]);
    expect(a).toEqual(b);
  });

  it('pushes a not-yet-learnt concept back out when it is dropped on a bubble', () => {
    const world = settled();
    const i = world.cells.findIndex((c) => c.id === 'frac_mul');
    const cell = world.cells[i];
    const target = world.bubbles.find((b) => b.topic === 'fractions');
    if (!cell || !target) throw new Error('missing fixture');
    expect(cellAt(world, cell.x, cell.y)).toBe(i);
    grab(world, i);
    dragTo(world, target.x, target.y);
    settle(world, 0.2);
    expect(dist(cell, target)).toBeLessThan(target.r);
    release(world);
    settle(world, 6);
    expect(dist(cell, target)).toBeGreaterThan(target.r);
  });

  it('pulls a learnt concept back into its bubble after it is dragged away', () => {
    const world = settled();
    const i = world.cells.findIndex((c) => c.id === 'deriv_sum');
    const cell = world.cells[i];
    const own = world.bubbles[cell?.bubble ?? -1];
    if (!cell || !own) throw new Error('missing fixture');
    grab(world, i);
    dragTo(world, 40, world.height - 40);
    release(world);
    settle(world, 6);
    expect(dist(cell, own)).toBeLessThan(own.r);
  });

  it('rescales on resize', () => {
    const world = settled();
    resizeWorld(world, 450, 700);
    for (const c of world.cells) expect(c.x).toBeLessThanOrEqual(450);
    for (const b of world.bubbles) expect(b.x + b.r).toBeLessThanOrEqual(450);
  });
});
