import { render, screen } from '@testing-library/react';
import { describe, expect, it } from 'vitest';
import { ProgressDots } from './ProgressDots';

describe('ProgressDots', () => {
  it('marks answered, current and remaining dots', () => {
    const { container } = render(<ProgressDots answered={2} max={5} label="Question 3" />);
    const states = [...container.querySelectorAll('[data-state]')].map((d) =>
      d.getAttribute('data-state'),
    );
    expect(states).toEqual(['done', 'done', 'current', 'todo', 'todo']);
    const bar = screen.getByRole('progressbar', { name: 'Question 3' });
    expect(bar).toHaveAttribute('aria-valuenow', '3');
  });
});
