import { render, screen, within } from '@testing-library/react';
import { describe, expect, it } from 'vitest';
import { ConceptMap, type ConceptMapNode } from './ConceptMap';

const nodes: ConceptMapNode[] = [
  { id: 'frac_equiv', prereqs: [], name: 'Equivalent fractions' },
  { id: 'frac_add', prereqs: ['frac_equiv'], name: 'Adding fractions' },
  { id: 'alg_frac', prereqs: ['frac_add'], name: 'Algebraic fractions' },
];

const labels = {
  title: 'Concept map',
  root: 'Your next step',
  mastered: 'You know this',
  open: 'Builds on your next step',
  needs: (names: string) => `Builds on: ${names}`,
};

describe('ConceptMap', () => {
  it('marks the root and mastered concepts in the picture', () => {
    const { container } = render(
      <ConceptMap concepts={nodes} rootId="frac_add" mastered={['frac_equiv']} labels={labels} />,
    );
    const status = (id: string) =>
      container.querySelector(`[data-concept="${id}"]`)?.getAttribute('data-status');
    expect(status('frac_add')).toBe('root');
    expect(status('frac_equiv')).toBe('mastered');
    expect(status('alg_frac')).toBe('open');
    // Two prerequisite arrows.
    expect(container.querySelectorAll('path[marker-end]')).toHaveLength(2);
    expect(screen.getByTestId('concept-map-svg')).toHaveAttribute('aria-hidden', 'true');
  });

  it('offers a text alternative list, top layer first', () => {
    render(
      <ConceptMap concepts={nodes} rootId="frac_add" mastered={['frac_equiv']} labels={labels} />,
    );
    const list = screen.getByRole('list', { name: 'Concept map' });
    const items = within(list).getAllByRole('listitem');
    expect(items.map((li) => li.textContent)).toEqual([
      'Algebraic fractions: Builds on your next step. Builds on: Adding fractions',
      'Adding fractions: Your next step. Builds on: Equivalent fractions',
      'Equivalent fractions: You know this',
    ]);
  });

  it('marks everything mastered when there is no root', () => {
    const { container } = render(
      <ConceptMap
        concepts={nodes}
        rootId={null}
        mastered={nodes.map((n) => n.id)}
        labels={labels}
      />,
    );
    expect(container.querySelectorAll('[data-status="mastered"]')).toHaveLength(3);
    expect(container.querySelectorAll('[data-status="root"]')).toHaveLength(0);
  });
});
