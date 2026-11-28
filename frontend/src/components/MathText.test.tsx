import { render } from '@testing-library/react';
import { describe, expect, it } from 'vitest';
import { MathText, splitMath } from './MathText';

describe('splitMath', () => {
  it('splits text and inline math', () => {
    expect(splitMath('Berechne $\\frac{1}{3} + \\frac{1}{4}$.')).toEqual([
      { kind: 'text', value: 'Berechne ' },
      { kind: 'math', value: '\\frac{1}{3} + \\frac{1}{4}' },
      { kind: 'text', value: '.' },
    ]);
  });

  it('keeps an unmatched dollar and escaped dollars as text', () => {
    expect(splitMath('costs 5$')).toEqual([{ kind: 'text', value: 'costs 5$' }]);
    expect(splitMath('a \\$ b')).toEqual([{ kind: 'text', value: 'a $ b' }]);
  });

  it('handles several math parts', () => {
    expect(splitMath('$a$ and $b$').map((s) => s.kind)).toEqual(['math', 'text', 'math']);
  });
});

describe('MathText', () => {
  it('renders math with KaTeX inside an LTR span and leaves text as text', () => {
    const { container } = render(
      <p dir="rtl">
        <MathText text="احسب $\frac{1}{2}$ الآن" />
      </p>,
    );
    const math = container.querySelector('span[dir="ltr"]');
    expect(math).not.toBeNull();
    expect(math?.querySelector('.katex')).not.toBeNull();
    expect(container.textContent).toContain('احسب');
  });

  it('renders a two-way table (array) on its own LTR line that scrolls sideways', () => {
    const table =
      '$\\begin{array}{l|cc} & \\text{Yes} & \\text{No} \\\\ \\hline \\text{A} & 14 & 3 \\end{array}$';
    const { container } = render(
      <p dir="rtl">
        <MathText text={`Table: ${table} What is P(A|B)? It costs \\$5.`} />
      </p>,
    );
    const math = container.querySelector('span[data-math="block"]');
    expect(math).not.toBeNull();
    expect(math).toHaveAttribute('dir', 'ltr');
    expect(math?.className).toContain('overflow-x-auto');
    expect(math).toHaveAttribute('tabindex', '0');
    expect(math).toHaveAttribute('role', 'region');
    expect(math).toHaveAttribute('aria-label', 'Table (scrolls sideways)');
    expect(math?.querySelector('.katex')).not.toBeNull();
    expect(container.textContent).toContain('Yes');
    expect(container.textContent).toContain('It costs $5.');
  });

  it('does not throw on invalid LaTeX', () => {
    expect(() => render(<MathText text="bad $\frac{$ math" />)).not.toThrow();
  });
});
