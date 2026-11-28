import { useId, useState } from 'react';
import { Link, useNavigate } from 'react-router';
import { textFor } from '../api/prefetch';
import { AnswerInput } from '../components/AnswerInput';
import { MathText } from '../components/MathText';
import { OfficialStatement } from '../components/OfficialStatement';
import { RepairStep } from '../components/RepairStep';
import { SourceCredit } from '../components/SourceCredit';
import { useContent } from '../content/ContentProvider';
import type { ContentIndex } from '../content/load';
import type { Concept, Question } from '../content/types';
import { useI18n } from '../i18n/useT';
import { isCorrect } from '../lib/answer';
import { textDirection } from '../lib/dir';
import { useSession } from '../state/session';
import {
  BTN_PRIMARY,
  BTN_SECONDARY,
  conceptName,
  freshQuestion,
  languageBarrierLikely,
  languageName,
  repairLanguage,
} from './flow';

type PracticeState = 'open' | 'notYet' | 'solved';

/**
 * Repair for content without prepared repair steps (v2: `repairs: []`), contract 7c.1:
 * what this step means (the official statement), one new practice question on the gap concept,
 * then the retry of the original exercise. No AI text anywhere.
 */
function RepairFallback({
  index,
  concept,
  question,
  textLangs,
  statementLangs,
}: {
  index: ContentIndex;
  concept: Concept | undefined;
  question: Question | undefined;
  /** Languages for the practice question, most wanted first. */
  textLangs: readonly string[];
  /** Languages for the official statement: think, class, English. */
  statementLangs: readonly string[];
}) {
  const { t } = useI18n();
  const ids = useId();
  const [state, setState] = useState<PracticeState>('open');
  const text = question
    ? textFor(question.text, question.id, textLangs, question.translation_status)
    : null;

  return (
    <div className="flex flex-col gap-6">
      {concept ? (
        <section
          aria-labelledby={`${ids}-meaning`}
          className="flex flex-col gap-3 rounded-xl border-s-4 border-primary bg-surface-raised p-4"
        >
          <h2 id={`${ids}-meaning`} className="text-lg font-semibold text-ink">
            {t('repair.meaning')}
          </h2>
          <OfficialStatement content={index.content} concept={concept} langs={statementLangs} />
        </section>
      ) : null}

      {question ? (
        <section
          aria-labelledby={`${ids}-practice`}
          className="flex flex-col gap-3 rounded-xl border-2 border-line bg-surface-raised p-4"
          data-testid="repair-practice"
          data-question={question.id}
        >
          <h2 id={`${ids}-practice`} className="text-lg font-semibold text-ink">
            {t('repair.practice')}
          </h2>
          <p className="text-sm text-ink-muted">{t('repair.practiceIntro')}</p>
          {text ? (
            <p lang={text.lang} dir={textDirection(text.lang)} className="text-lg text-ink">
              <MathText text={text.text} />
            </p>
          ) : null}
          <SourceCredit source={question.source} auto={text?.auto ?? false} />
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
                  setState(isCorrect(raw, question.answer) === true ? 'solved' : 'notYet');
                }}
              />
              <p aria-live="polite" className="min-h-6 text-base text-warn">
                {state === 'notYet' ? t('repair.notYetFallback') : null}
              </p>
            </>
          )}
        </section>
      ) : (
        <p className="text-base text-ink">{t('repair.noPractice')}</p>
      )}

      <div className="flex flex-wrap gap-3">
        {!question || state === 'solved' ? (
          <Link to="/retry" className={BTN_PRIMARY}>
            {t('repair.toRetry')}
          </Link>
        ) : (
          <Link to="/retry" className={BTN_SECONDARY}>
            {t('repair.skipToRetry')}
          </Link>
        )}
      </div>
    </div>
  );
}

/** Repair path for the root concept: prepared steps when the content has them, else the fallback. */
export function Repair() {
  const { t, lang: uiLang } = useI18n();
  const content = useContent();
  const session = useSession();
  const { state } = session;
  const navigate = useNavigate();
  const ids = useId();

  if (content.status === 'loading') return <p role="status">{t('content.loading')}</p>;
  if (content.status === 'error') return <p role="alert">{t('content.error')}</p>;

  const { index } = content;
  const d = state.diagnosis;
  if (!d) {
    return (
      <section className="flex flex-col gap-4">
        <p>{t('result.noDiagnosis')}</p>
        <Link to="/" className={`${BTN_PRIMARY} self-start`}>
          {t('result.startLink')}
        </Link>
      </section>
    );
  }

  const thinkLang = state.thinkLang ?? state.classLang;
  const lang = repairLanguage(d, thinkLang, state.classLang);
  const langs = [lang, state.classLang, thinkLang, uiLang];
  const rootName = d.root ? conceptName(index, d.root, uiLang, ...langs).text : '';
  const repair = d.root ? index.repairs.get(d.root) : undefined;
  const showLanguageNote = languageBarrierLikely(d) && thinkLang !== state.classLang;

  const header = (
    <header className="flex flex-col gap-3">
      <h1 id={`${ids}-title`} className="text-2xl font-bold text-ink sm:text-3xl">
        {t('repair.title', { concept: rootName })}
      </h1>
      {showLanguageNote ? (
        <p className="flex flex-wrap items-center gap-3 rounded-xl bg-primary/10 p-4 text-base text-ink">
          <span>{t('repair.languageNote', { language: languageName(lang, uiLang) })}</span>
          <Link to="/words" className={BTN_SECONDARY}>
            {t('repair.wordsLink')}
          </Link>
        </p>
      ) : null}
    </header>
  );

  if (!repair || repair.steps.length === 0) {
    if (!d.root) {
      return (
        <section aria-labelledby={`${ids}-title`} className="flex flex-col gap-6">
          {header}
          <Link to="/retry" className={`${BTN_PRIMARY} self-start`}>
            {t('repair.toRetry')}
          </Link>
        </section>
      );
    }
    return (
      <section aria-labelledby={`${ids}-title`} className="flex flex-col gap-6">
        {header}
        <RepairFallback
          index={index}
          concept={index.concepts.get(d.root)}
          question={freshQuestion(index, d.root, state.answers)}
          textLangs={langs}
          statementLangs={[thinkLang, state.classLang, 'en']}
        />
      </section>
    );
  }

  const total = repair.steps.length;
  const stepIndex = Math.min(state.repairStep, total);
  const step = repair.steps[stepIndex];

  return (
    <section aria-labelledby={`${ids}-title`} className="flex flex-col gap-6">
      {header}
      {step ? (
        <RepairStep
          key={stepIndex}
          step={step}
          exercises={step.exercises
            .map((id) => index.questions.get(id))
            .filter((q): q is Question => q !== undefined)}
          stepNumber={stepIndex + 1}
          total={total}
          langs={langs}
          nextLabel={stepIndex + 1 < total ? t('repair.nextStep') : t('repair.toRetry')}
          onNext={() => {
            session.advanceRepair();
            if (stepIndex + 1 >= total) void navigate('/retry');
          }}
        />
      ) : (
        <div className="flex flex-col gap-4">
          <p role="status" className="text-lg text-ink">
            {t('repair.done')}
          </p>
          <Link to="/retry" className={`${BTN_PRIMARY} self-start`}>
            {t('repair.toRetry')}
          </Link>
        </div>
      )}
    </section>
  );
}

export default Repair;
