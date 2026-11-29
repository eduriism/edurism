import { useEffect, useId, useRef, useState } from 'react';
import type { Question, RepairStep as RepairStepData } from '../content/types';
import { useT } from '../i18n/useT';
import { isCorrect } from '../lib/answer';
import { textDirection } from '../lib/dir';
import { pickText } from '../pages/flow';
import { AnswerInput } from './AnswerInput';
import { Arrow } from './Arrow';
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
    <section aria-labelledby={`${id}-title`} className="card flex flex-col gap-6">
      <header className="flex flex-col gap-1">
        <p className="sr-only">{t('repair.progress', { current: stepNumber, total })}</p>
        <h2
          id={`${id}-title`}
          ref={headingRef}
          tabIndex={-1}
          lang={title?.lang}
          dir={title ? textDirection(title.lang) : undefined}
          className="text-step-2 leading-snug font-semibold text-navy"
        >
          {title ? <MathText text={title.text} /> : null}
        </h2>
      </header>

      {example ? (
        <div className="flex flex-col gap-3 rounded-3xl bg-navy p-5 text-cloud sm:p-7">
          <h3 className="chip self-start bg-harbor text-cloud">{t('repair.example')}</h3>
          <p
            lang={example.lang}
            dir={textDirection(example.lang)}
            className="text-lg leading-relaxed text-cloud"
          >
            <MathText text={example.text} />
          </p>
        </div>
      ) : null}

      <div className="flex flex-col gap-4">
        <h3 className="text-step-1 font-semibold text-navy">{t('repair.yourTurn')}</h3>
        <ol className="flex flex-col gap-4">
          {exercises.map((q, i) => {
            const text = pickText(q.text, ...langs);
            const state = states[i] ?? 'open';
            return (
              <li
                key={q.id}
                aria-labelledby={`${id}-ex-${i}`}
                className={`flex flex-col gap-3 rounded-2xl p-4 transition-shadow sm:p-5 ${state === 'solved' ? 'bg-white ring-2 ring-navy' : 'bg-cloud'}`}
                data-state={state}
              >
                <p className="flex items-center gap-3">
                  <span
                    aria-hidden="true"
                    className="flex size-8 shrink-0 items-center justify-center rounded-full bg-white text-sm font-semibold text-navy ring-1 ring-mist tabular-nums"
                  >
                    {i + 1}
                  </span>
                  <span id={`${id}-ex-${i}`} className="text-sm font-medium text-slate">
                    {t('repair.exercise', { n: i + 1 })}
                  </span>
                </p>
                {text ? (
                  <p lang={text.lang} dir={textDirection(text.lang)} className="text-lg text-navy">
                    <MathText text={text.text} />
                  </p>
                ) : null}
                {state === 'solved' ? (
                  <p
                    role="status"
                    className="inline-flex items-center gap-2 text-base font-semibold text-navy"
                  >
                    <span aria-hidden="true" className="found-node node-pop size-5" />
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
                    <p aria-live="polite" className="min-h-6 text-base text-coral-ink">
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
          className="btn-primary step-enter min-h-14 self-start px-8 text-lg"
        >
          {nextLabel}
          <Arrow />
        </button>
      ) : null}
    </section>
  );
}

export default RepairStep;
