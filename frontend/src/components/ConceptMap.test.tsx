import { fireEvent, render, screen, within } from '@testing-library/react';
import { describe, expect, it, vi } from 'vitest';
import { ConceptMap, type ConceptMapNode } from './ConceptMap';
import type { ConceptEvidence } from './conceptMapLayout';

const nodes: ConceptMapNode[] = [
  { id: 'frac_equiv', prereqs: [], name: 'Equivalent fractions' },
  { id: 'frac_add', prereqs: ['frac_equiv'], name: 'Adding fractions' },
  { id: 'alg_frac', prereqs: ['frac_add'], name: 'Algebraic fractions' },
];

const labels = {
  title: 'Concept map',
  correct: 'Every answer right',
  wrong: 'An answer not right yet',
  untested: 'Not asked',
  root: 'Your next step',
  language: 'The words got in the way',
  needs: (names: string) => `Builds on: ${names}`,
};

const evidence = new Map<string, ConceptEvidence>([
  ['frac_equiv', { right: 1, wrong: 1, languageBadge: true }],
  ['frac_add', { right: 0, wrong: 2, languageBadge: false }],
]);

describe('ConceptMap', () => {
  it('colours from the answers, marks the root separately and shows the language badge', () => {
    const { container } = render(
      <ConceptMap concepts={nodes} rootId="frac_add" evidence={evidence} labels={labels} />,
    );
    const node = (id: string) => container.querySelector(`[data-concept="${id}"]`);
    expect(node('frac_add')?.getAttribute('data-status')).toBe('wrong');
    expect(node('frac_add')?.getAttribute('data-root')).toBe('true');
    expect(node('frac_equiv')?.getAttribute('data-status')).toBe('wrong');
    expect(node('frac_equiv')?.getAttribute('data-language')).toBe('true');
    expect(node('alg_frac')?.getAttribute('data-status')).toBe('untested');
    // Not colour only: every node has an icon, the root a marker.
    expect(node('frac_add')?.textContent).toContain('✗');
    expect(node('alg_frac')?.textContent).toContain('?');
    expect(screen.getAllByTestId('root-mark')).toHaveLength(1);
    expect(screen.getAllByTestId('language-badge')).toHaveLength(1);
    // Two prerequisite arrows; the picture is hidden from screen readers.
    expect(container.querySelectorAll('path[marker-end]')).toHaveLength(2);
    expect(screen.getByTestId('concept-map-svg')).toHaveAttribute('aria-hidden', 'true');
  });

  it('shows green with a check mark when every answer was right', () => {
    const { container } = render(
      <ConceptMap
        concepts={nodes}
        rootId={null}
        evidence={new Map([['alg_frac', { right: 2, wrong: 0, languageBadge: false }]])}
        labels={labels}
      />,
    );
    const node = container.querySelector('[data-concept="alg_frac"]');
    expect(node?.getAttribute('data-status')).toBe('correct');
    expect(node?.textContent).toContain('✓');
    expect(container.querySelectorAll('[data-root]')).toHaveLength(0);
  });

  it('offers a text alternative with the same information, top layer first', () => {
    render(<ConceptMap concepts={nodes} rootId="frac_add" evidence={evidence} labels={labels} />);
    const list = screen.getByRole('list', { name: 'Concept map' });
    const items = within(list).getAllByRole('listitem');
    expect(items.map((li) => li.textContent)).toEqual([
      'Algebraic fractions: Not asked. Builds on: Adding fractions',
      'Adding fractions: An answer not right yet. Your next step. Builds on: Equivalent fractions',
      'Equivalent fractions: An answer not right yet. The words got in the way',
    ]);
  });

  it('keeps whole words in labels and reports clicks on a node', () => {
    const onSelect = vi.fn();
    const name =
      'Wahrscheinlichkeitsrechnung mit bedingten Ereignissen in Vierfeldertafeln verstehen';
    const { container } = render(
      <ConceptMap
        concepts={[{ id: 'long', prereqs: [], name }]}
        rootId={null}
        evidence={new Map()}
        labels={labels}
        onSelect={onSelect}
      />,
    );
    const words = new Set(name.split(' '));
    const tspans = [...container.querySelectorAll('tspan')].map((t) => t.textContent);
    expect(tspans.length).toBeGreaterThan(1);
    for (const line of tspans) {
      for (const w of line.replace('…', '').split(' ')) expect(words.has(w)).toBe(true);
    }
    const node = container.querySelector('[data-concept="long"]');
    if (!node) throw new Error('no node');
    expect(node.querySelector('title')?.textContent).toBe(name);
    fireEvent.click(node);
    expect(onSelect).toHaveBeenCalledWith('long');
  });
});
