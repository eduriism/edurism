import { fireEvent, render, screen } from '@testing-library/react';
import { describe, expect, it, vi } from 'vitest';
import type { Question, RepairStep as RepairStepData } from '../content/types';
import { I18nProvider } from '../i18n/I18nProvider';
import { RepairStep } from './RepairStep';

function question(id: string, answer: string, en: string): Question {
  return {
    id,
    concept: 'frac_add',
    answer,
    answer_type: 'fraction',
    text: { en, de: `DE ${en}` },
    key_terms: [],
    mistakes: [],
    translation_status: { en: 'human' },
  };
}

const step: RepairStepData = {
  title: { en: 'Same denominator', de: 'Gleicher Nenner' },
  worked_example: { en: '$\\frac{1}{5} + \\frac{2}{5} = \\frac{3}{5}$', de: 'Beispiel' },
  exercises: ['a', 'b'],
};
const exercises = [question('a', '5/8', 'Add one'), question('b', '3/4', 'Add two')];

function renderStep(onNext = vi.fn(), langs = ['en']) {
  render(
    <I18nProvider lang="en">
      <RepairStep
        step={step}
        exercises={exercises}
        stepNumber={1}
        total={3}
        langs={langs}
        nextLabel="Next step"
        onNext={onNext}
      />
    </I18nProvider>,
  );
  return onNext;
}

function answer(index: number, value: string) {
  const inputs = screen.getAllByRole('textbox');
  const input = inputs[index];
  if (!input) throw new Error('missing input');
  fireEvent.change(input, { target: { value } });
  const form = input.closest('form');
  if (!form) throw new Error('missing form');
  fireEvent.submit(form);
}

describe('RepairStep', () => {
  it('shows the title, worked example and exercises in the preferred language', () => {
    renderStep(vi.fn(), ['de', 'en']);
    expect(screen.getByRole('heading', { level: 2 })).toHaveTextContent('Gleicher Nenner');
    expect(screen.getByText('DE Add one')).toBeInTheDocument();
    expect(screen.getByText('Step 1 of 3')).toBeInTheDocument();
  });

  it('only offers the next step after every exercise is solved', () => {
    const onNext = renderStep();
    expect(screen.queryByRole('button', { name: 'Next step' })).toBeNull();

    answer(0, '2/7');
    expect(screen.getByText(/Not yet/)).toBeInTheDocument();
    answer(0, '10/16'); // equivalent fraction counts
    expect(screen.getAllByText('Correct!')).toHaveLength(1);
    expect(screen.queryByRole('button', { name: 'Next step' })).toBeNull();

    answer(0, '0,75');
    expect(screen.getAllByText('Correct!')).toHaveLength(2);
    fireEvent.click(screen.getByRole('button', { name: 'Next step' }));
    expect(onNext).toHaveBeenCalledTimes(1);
  });

  it('says it could not read an answer instead of calling it wrong', () => {
    renderStep();
    answer(0, 'abc');
    expect(screen.getByText(/couldn't read that/)).toBeInTheDocument();
    expect(screen.queryByText(/Not yet/)).toBeNull();
  });
});
