import { useId, useState, type SubmitEvent } from 'react';

import { useT } from '../i18n/useT';
import type { MessageKey } from '../i18n/translate';
import { parseAnswer, type Fraction, type ParseError } from '../lib/answer';

export interface AnswerInputProps {
  /** Visible, already translated label (e.g. the question prompt or "Your answer"). */
  label: string;
  /** Called only with a readable answer. Grading is the caller's job. */
  onSubmit: (raw: string, value: Fraction) => void;
  disabled?: boolean;
  /** Translated hint under the label. Defaults to `answer.hint`; pass `null` to hide it. */
  hint?: string | null;
  /** Translated button text. Defaults to `answer.submit`. */
  submitLabel?: string;
  autoFocus?: boolean;
}

const ERROR_KEYS: Record<ParseError, MessageKey> = {
  empty: 'answer.empty',
  unreadable: 'answer.unreadable',
  zero_denominator: 'answer.zeroDenominator',
};

/**
 * Numeric answer field. On unreadable input it says "I couldn't read that",
 * never "wrong". Remount it (`key`) to clear it for the next question.
 */
export function AnswerInput({
  label,
  onSubmit,
  disabled = false,
  hint,
  submitLabel,
  autoFocus = false,
}: AnswerInputProps) {
  const t = useT();
  const baseId = useId();
  const inputId = `${baseId}-input`;
  const hintId = `${baseId}-hint`;
  const errorId = `${baseId}-error`;

  const [raw, setRaw] = useState('');
  const [error, setError] = useState<ParseError | null>(null);

  const hintText = hint === undefined ? t('answer.hint') : hint;
  const describedBy = [hintText ? hintId : null, error ? errorId : null].filter(Boolean).join(' ');

  function handleSubmit(e: SubmitEvent<HTMLFormElement>) {
    e.preventDefault();
    if (disabled) return;
    const result = parseAnswer(raw);
    if (!result.ok) {
      setError(result.error);
      return;
    }
    setError(null);
    onSubmit(raw, result.value);
  }

  return (
    <form onSubmit={handleSubmit} noValidate className="w-full">
      <label htmlFor={inputId} className="block text-lg font-semibold text-ink">
        {label}
      </label>
      {hintText ? (
        <p id={hintId} className="mt-1 text-sm text-ink-muted">
          {hintText}
        </p>
      ) : null}
      <div className="mt-2 flex gap-2">
        <input
          id={inputId}
          type="text"
          inputMode="decimal"
          dir="ltr"
          autoComplete="off"
          autoCorrect="off"
          autoCapitalize="off"
          spellCheck={false}
          // eslint-disable-next-line jsx-a11y/no-autofocus -- opt-in, used when a question screen opens
          autoFocus={autoFocus}
          value={raw}
          disabled={disabled}
          aria-invalid={error !== null}
          aria-describedby={describedBy || undefined}
          onChange={(e) => {
            setRaw(e.target.value);
            if (error !== null) setError(null);
          }}
          className="block min-h-11 w-full min-w-0 rounded-lg border-2 border-ink-muted bg-surface-raised px-3 py-2 text-lg text-ink focus:border-primary focus:outline-none focus-visible:ring-4 focus-visible:ring-focus disabled:opacity-60 aria-invalid:border-warn"
        />
        <button
          type="submit"
          disabled={disabled}
          className="min-h-11 min-w-11 shrink-0 rounded-lg bg-primary px-4 py-2 text-base font-semibold text-surface-raised hover:bg-primary-strong focus-visible:outline-3 focus-visible:outline-offset-2 focus-visible:outline-focus disabled:opacity-60"
        >
          {submitLabel ?? t('answer.submit')}
        </button>
      </div>
      <p id={errorId} aria-live="polite" className="mt-2 min-h-6 text-base text-warn">
        {error ? t(ERROR_KEYS[error]) : null}
      </p>
    </form>
  );
}

export default AnswerInput;
