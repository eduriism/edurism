import { useEffect, useId, useRef, useState } from 'react';
import type { Question, RepairStep as RepairStepData } from '../content/types';
import { useT } from '../i18n/useT';
import { isCorrect } from '../lib/answer';
import { textDirection } from '../lib/dir';
import { pickText } from '../pages/flow';
import { AnswerInput } from './AnswerInput';
import { MathText } from './MathText';

export interface RepairStepProps {
  step: RepairStepData;
  /** Resolved exercise questions of this step, in order. */
  exercises: readonly Question[];
  /** 1-based. */
  stepNumber: number;
  total: number;
  /** Preferred text languages, most wanted first (e.g. think language, then class language). */
  langs: readonly string[];
  /** Translated label of the button shown once every exercise is solved. */
  nextLabel: string;
  onNext: () => void;
}

type ExerciseState = 'open' | 'notYet' | 'solved';

/** One repair step: a worked example, then exercises the learner must solve. */
export function RepairStep({
  step,
  exercises,
  stepNumber,
  total,
  langs,
  nextLabel,
  onNext,
}: RepairStepProps) {
  const t = useT();
  const id = useId();
  const headingRef = useRef<HTMLHeadingElement>(null);
  const [states, setStates] = useState<ExerciseState[]>(() => exercises.map(() => 'open'));

  // Move focus to the new step so keyboard and screen-reader users start at the top.
  useEffect(() => {
    headingRef.current?.focus();
  }, []);

  const title = pickText(step.title, ...langs);
  const example = pickText(step.worked_example, ...langs);
  const allSolved = states.every((s) => s === 'solved');

  return (
    <section aria-labelledby={`${id}-title`} className="flex flex-col gap-5">
      <header className="flex flex-col gap-1">
        <p className="text-sm font-medium text-ink-muted">
          {t('repair.progress', { current: stepNumber, total })}
        </p>
        <h2
          id={`${id}-title`}
          ref={headingRef}
          tabIndex={-1}
          lang={title?.lang}
          dir={title ? textDirection(title.lang) : undefined}
          className="text-xl font-bold text-ink sm:text-2xl"
        >
          {title ? <MathText text={title.text} /> : null}
        </h2>
      </header>

      {example ? (
        <div className="flex flex-col gap-2 rounded-xl border-s-4 border-primary bg-surface-raised p-4">
          <h3 className="text-sm font-semibold uppercase tracking-wide text-ink-muted">
            {t('repair.example')}
          </h3>
          <p lang={example.lang} dir={textDirection(example.lang)} className="text-lg text-ink">
            <MathText text={example.text} />
          </p>
        </div>
      ) : null}

      <div className="flex flex-col gap-4">
        <h3 className="text-lg font-semibold text-ink">{t('repair.yourTurn')}</h3>
        <ol className="flex flex-col gap-4">
          {exercises.map((q, i) => {
            const text = pickText(q.text, ...langs);
            const state = states[i] ?? 'open';
            return (
              <li
                key={q.id}
                aria-labelledby={`${id}-ex-${i}`}
                className="flex flex-col gap-3 rounded-xl border-2 border-line bg-surface-raised p-4"
                data-state={state}
              >
                <p id={`${id}-ex-${i}`} className="text-sm font-medium text-ink-muted">
                  {t('repair.exercise', { n: i + 1 })}
                </p>
                {text ? (
                  <p lang={text.lang} dir={textDirection(text.lang)} className="text-lg text-ink">
                    <MathText text={text.text} />
                  </p>
                ) : null}
                {state === 'solved' ? (
                  <p role="status" className="text-base font-semibold text-success">
                    <span aria-hidden="true">✓ </span>
                    {t('repair.correct')}
                  </p>
                ) : (
                  <>
                    <AnswerInput
                      label={t('repair.yourAnswer')}
                      onSubmit={(raw) => {
                        const ok = isCorrect(raw, q.answer) === true;
                        setStates((prev) =>
                          prev.map((s, j) => (j === i ? (ok ? 'solved' : 'notYet') : s)),
                        );
                      }}
                    />
                    <p aria-live="polite" className="min-h-6 text-base text-warn">
                      {state === 'notYet' ? t('repair.notYet') : null}
                    </p>
                  </>
                )}
              </li>
            );
          })}
        </ol>
      </div>

      {allSolved ? (
        <button
          type="button"
          onClick={onNext}
          className="inline-flex min-h-11 items-center justify-center self-start rounded-lg bg-primary px-6 py-2 text-base font-semibold text-surface-raised hover:bg-primary-strong"
        >
          {nextLabel}
        </button>
      ) : null}
    </section>
  );
}

export default RepairStep;
