import { fireEvent, render, screen } from '@testing-library/react';
import { describe, expect, it, vi } from 'vitest';

import { I18nProvider } from '../i18n/I18nProvider';
import { fraction } from '../lib/fraction';
import { AnswerInput } from './AnswerInput';

function setup(lang = 'en', disabled = false) {
  const onSubmit = vi.fn();
  render(
    <I18nProvider lang={lang}>
      <AnswerInput label="Your answer" onSubmit={onSubmit} disabled={disabled} />
    </I18nProvider>,
  );
  const input = screen.getByRole('textbox', { name: 'Your answer' });
  return { onSubmit, input };
}

describe('AnswerInput', () => {
  it('is a labelled decimal input', () => {
    const { input } = setup();
    expect(input).toHaveAttribute('inputmode', 'decimal');
    expect(input).toHaveAttribute('dir', 'ltr');
    expect(screen.getByRole('button', { name: 'Check' })).toBeInTheDocument();
  });

  it('submits a readable answer on Enter with its exact value', () => {
    const { onSubmit, input } = setup();
    fireEvent.change(input, { target: { value: '0,5' } });
    fireEvent.submit(input);
    expect(onSubmit).toHaveBeenCalledWith('0,5', fraction(BigInt(1), BigInt(2)));
  });

  it('submits via the button', () => {
    const { onSubmit, input } = setup();
    fireEvent.change(input, { target: { value: '− 2/4' } });
    fireEvent.click(screen.getByRole('button', { name: 'Check' }));
    expect(onSubmit).toHaveBeenCalledWith('− 2/4', fraction(BigInt(-1), BigInt(2)));
  });

  it('says "I couldn\'t read that" (never "wrong") on unreadable input', () => {
    const { onSubmit, input } = setup();
    fireEvent.change(input, { target: { value: 'abc' } });
    fireEvent.submit(input);
    expect(onSubmit).not.toHaveBeenCalled();
    const msg = screen.getByText(/I couldn't read that/);
    expect(msg).toHaveAttribute('aria-live', 'polite');
    expect(msg.textContent).not.toMatch(/wrong/i);
    expect(input).toHaveAttribute('aria-invalid', 'true');
    expect(input.getAttribute('aria-describedby')).toContain(msg.id);

    fireEvent.change(input, { target: { value: '1/2' } });
    expect(input).toHaveAttribute('aria-invalid', 'false');
    expect(msg).toBeEmptyDOMElement();
  });

  it.each(['1 1/2', '1 4/31', '1,200', '1.200'])(
    'does not submit %s: "I couldn\'t read that" (used by diagnosis, practice and retry)',
    (value) => {
      const { onSubmit, input } = setup();
      fireEvent.change(input, { target: { value } });
      fireEvent.submit(input);
      expect(onSubmit).not.toHaveBeenCalled();
      expect(screen.getByText(/I couldn't read that/)).toBeInTheDocument();
    },
  );

  it('asks for an answer when empty and explains 1/0', () => {
    const { input } = setup();
    fireEvent.submit(input);
    expect(screen.getByText('Please type your answer first.')).toBeInTheDocument();
    fireEvent.change(input, { target: { value: '1/0' } });
    fireEvent.submit(input);
    expect(screen.getByText(/can't be 0/)).toBeInTheDocument();
  });

  it('is translated', () => {
    const { input } = setup('de');
    expect(screen.getByRole('button', { name: 'Prüfen' })).toBeInTheDocument();
    fireEvent.change(input, { target: { value: '?' } });
    fireEvent.submit(input);
    expect(screen.getByText(/Das konnte ich nicht lesen/)).toBeInTheDocument();
  });

  it('does not submit while disabled', () => {
    const { onSubmit, input } = setup('en', true);
    fireEvent.change(input, { target: { value: '3' } });
    fireEvent.submit(input);
    expect(onSubmit).not.toHaveBeenCalled();
  });
});
