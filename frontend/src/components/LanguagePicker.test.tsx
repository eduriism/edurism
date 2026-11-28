import { fireEvent, render, screen } from '@testing-library/react';
import { useState } from 'react';
import { describe, expect, it, vi } from 'vitest';
import { buildLanguageOptions, filterLanguages, LanguagePicker } from './LanguagePicker';

function Harness({ onChange }: { onChange?: (c: string) => void }) {
  const [value, setValue] = useState<string | null>('de');
  return (
    <LanguagePicker
      label="Which language is your class in?"
      value={value}
      uiLang="en"
      noResultsText="No language found"
      pinned={['de', 'en']}
      onChange={(c) => {
        setValue(c);
        onChange?.(c);
      }}
    />
  );
}

describe('language options', () => {
  it('names languages in the UI language and in their own name', () => {
    const opts = buildLanguageOptions('en');
    const tr = opts.find((o) => o.code === 'tr');
    expect(tr?.name).toBe('Turkish');
    expect(tr?.nativeName).toBe('Türkçe');
    expect(opts.length).toBeGreaterThan(100);
  });

  it('finds a language by its own name, without accents', () => {
    const opts = buildLanguageOptions('en');
    expect(filterLanguages(opts, 'turkce')[0]?.code).toBe('tr');
    expect(filterLanguages(opts, 'arab')[0]?.code).toBe('ar');
  });
});

describe('LanguagePicker', () => {
  it('follows the combobox pattern with the keyboard', () => {
    const onChange = vi.fn();
    render(<Harness onChange={onChange} />);
    const input = screen.getByRole('combobox', { name: 'Which language is your class in?' });
    expect(input).toHaveAttribute('aria-expanded', 'false');
    expect(input).toHaveValue('German (Deutsch)');

    fireEvent.focus(input);
    fireEvent.change(input, { target: { value: 'türk' } });
    expect(input).toHaveAttribute('aria-expanded', 'true');
    const active = input.getAttribute('aria-activedescendant');
    expect(active).toBeTruthy();
    expect(document.getElementById(active ?? '')).toHaveTextContent('Turkish');

    fireEvent.keyDown(input, { key: 'Enter' });
    expect(onChange).toHaveBeenCalledWith('tr');
    expect(input).toHaveAttribute('aria-expanded', 'false');
    expect(input).toHaveValue('Turkish (Türkçe)');
  });

  it('moves with arrow keys and closes with Escape without changing the value', () => {
    const onChange = vi.fn();
    render(<Harness onChange={onChange} />);
    const input = screen.getByRole('combobox');
    fireEvent.keyDown(input, { key: 'ArrowDown' });
    expect(input).toHaveAttribute('aria-expanded', 'true');
    // Pinned languages come first; the selected one (de) is active.
    expect(
      document.getElementById(input.getAttribute('aria-activedescendant') ?? ''),
    ).toHaveTextContent('German');
    fireEvent.keyDown(input, { key: 'ArrowDown' });
    expect(
      document.getElementById(input.getAttribute('aria-activedescendant') ?? ''),
    ).toHaveTextContent('English');
    fireEvent.keyDown(input, { key: 'Escape' });
    expect(input).toHaveAttribute('aria-expanded', 'false');
    expect(onChange).not.toHaveBeenCalled();
    expect(input).toHaveValue('German (Deutsch)');
  });

  it('shows a message when nothing matches', () => {
    render(<Harness />);
    const input = screen.getByRole('combobox');
    fireEvent.change(input, { target: { value: 'zzzzqq' } });
    expect(screen.getByText('No language found')).toBeInTheDocument();
  });
});
