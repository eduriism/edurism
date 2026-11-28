import { render, screen, within } from '@testing-library/react';
import { describe, expect, it } from 'vitest';
import { ConceptCells, type CellNode, type CellTopic } from './ConceptCells';

const nodes: CellNode[] = [
  { id: 'frac_concept', prereqs: [], name: 'What a fraction is', topic: 'fractions' },
  { id: 'frac_equiv', prereqs: ['frac_concept'], name: 'Equivalent fractions', topic: 'fractions' },
  { id: 'frac_add', prereqs: ['frac_equiv'], name: 'Adding fractions', topic: 'fractions' },
  { id: 'alg_frac', prereqs: ['frac_add'], name: 'Algebraic fractions', topic: 'algebra' },
];

const labels = {
  title: 'Concept map',
  root: 'Your next step',
  mastered: 'You know this',
  open: 'Builds on your next step',
  needs: (names: string) => `Builds on: ${names}`,
  pause: 'Stop the motion',
  play: 'Start the motion',
  drag: 'You can drag the circles.',
};

const topics: CellTopic[] = [
  { id: 'fractions', name: 'Fractions', color: 2 },
  { id: 'algebra', name: 'Algebra', color: 4 },
];

describe('ConceptCells', () => {
  it('draws a bubble per topic and marks each concept', () => {
    const { container } = render(
      <ConceptCells
        concepts={nodes}
        topics={topics}
        rootId="frac_add"
        mastered={['frac_concept', 'frac_equiv']}
        labels={labels}
      />,
    );
    const status = (id: string) =>
      container.querySelector(`[data-concept="${id}"]`)?.getAttribute('data-status');
    expect(status('frac_add')).toBe('root');
    expect(status('frac_equiv')).toBe('mastered');
    expect(status('alg_frac')).toBe('open');
    expect(screen.getAllByTestId('topic-bubble')).toHaveLength(2);
    expect(screen.getAllByTestId('concept-link')).toHaveLength(1);
  });

  it('shows the concept titles in the picture', () => {
    render(
      <ConceptCells
        concepts={nodes}
        topics={topics}
        rootId="frac_add"
        mastered={[]}
        labels={labels}
      />,
    );
    const svg = screen.getByTestId('concept-cells-svg');
    expect(within(svg).getByText('Adding fractions')).toBeInTheDocument();
    // Topic titles sit on top of the bubbles.
    expect(within(svg).getByText('Fractions')).toBeInTheDocument();
    expect(within(svg).getByText('Algebra')).toBeInTheDocument();
  });

  it('has a text alternative', () => {
    render(
      <ConceptCells
        concepts={nodes}
        topics={topics}
        rootId="frac_add"
        mastered={['frac_equiv']}
        labels={labels}
      />,
    );
    const list = screen.getByRole('list', { name: 'Concept map' });
    expect(
      within(list).getByText(/Fractions: Adding fractions: Your next step/),
    ).toBeInTheDocument();
    expect(within(list).getByText(/Equivalent fractions: You know this/)).toBeInTheDocument();
  });
});
