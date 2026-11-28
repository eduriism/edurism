import { useEffect, useId, useRef, useState } from 'react';
import { Link, useNavigate } from 'react-router';
import { textFor } from '../api/prefetch';
import { AnswerInput } from '../components/AnswerInput';
import { MathText } from '../components/MathText';
import { OfficialStatement } from '../components/OfficialStatement';
import { RepairStep } from '../components/RepairStep';
import { SourceCredit } from '../components/SourceCredit';
import { useContent } from '../content/ContentProvider';
import type { ContentIndex } from '../content/load';
import { shown, statementText, withStatus } from '../content/machine';
import type { Concept, Question } from '../content/types';
import { useI18n } from '../i18n/useT';
import { isCorrect } from '../lib/answer';
import { textDirection } from '../lib/dir';
import { useSession } from '../state/session';
import { NoNextStep } from '../components/NoNextStep';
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
 * The gap step for content without prepared repair steps (v2: `repairs: []`), contract 7c.1:
 * what this step means (the official statement), one new practice question on the gap concept,
 * then the retry of the original exercise. No AI text anywhere.
 */
function GapStep({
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
  // Wrong tries so far: a new key re-announces "Not yet" on every wrong answer.
  const [tries, setTries] = useState(0);
  const solvedRef = useRef<HTMLParagraphElement>(null);
  useEffect(() => {
    if (state === 'solved') solvedRef.current?.focus();
  }, [state]);
  const text = question
    ? withStatus(textFor(question.text, question.id, textLangs), question.translation_status)
    : null;

  return (
    <div className="flex flex-col gap-8">
      {concept ? (
        <section
          aria-labelledby={`${ids}-meaning`}
          className="flex flex-col gap-3 rounded-3xl border-2 border-mist bg-white p-5 sm:p-7"
        >
          <h2 id={`${ids}-meaning`} className="text-step-1 font-semibold text-navy">
            {t('repair.meaning')}
          </h2>
          <OfficialStatement content={index.content} concept={concept} langs={statementLangs} />
        </section>
      ) : null}

      {question ? (
        <section
          aria-labelledby={`${ids}-practice`}
          className="flex flex-col gap-4 rounded-3xl border-2 border-navy bg-white p-5 sm:p-7"
          data-testid="repair-practice"
          data-question={question.id}
        >
          <div className="flex flex-col gap-1">
            <h2 id={`${ids}-practice`} className="text-step-1 font-semibold text-navy">
              {t('repair.practice')}
            </h2>
            <p className="text-base text-slate">{t('repair.practiceIntro')}</p>
          </div>
          {text ? (
            <div className="flex flex-col gap-2">
              {text.auto ? <p className="text-sm text-slate">{t('translation.auto')}</p> : null}
              <p
                lang={text.lang}
                dir={textDirection(text.lang)}
                className="text-step-1 leading-relaxed text-navy"
              >
                <MathText text={text.text} />
              </p>
              <SourceCredit source={question.source} auto={text.auto} />
            </div>
          ) : null}
          {state === 'solved' ? (
            <p
              ref={solvedRef}
              tabIndex={-1}
              role="status"
              className="inline-flex items-center gap-2 text-base font-semibold text-navy"
            >
              <span aria-hidden="true" className="found-node size-5" />
              {t('repair.correct')}
            </p>
          ) : (
            <>
              <AnswerInput
                label={t('repair.yourAnswer')}
                onSubmit={(raw) => {
                  const ok = isCorrect(raw, question.answer) === true;
                  setState(ok ? 'solved' : 'notYet');
                  if (!ok) setTries((n) => n + 1);
                }}
              />
              <div aria-live="polite" className="min-h-6">
                {state === 'notYet' ? (
                  <p key={tries} className="text-base text-coral-ink" data-try={tries}>
                    {t('repair.notYetFallback')}
                  </p>
                ) : null}
              </div>
            </>
          )}
        </section>
      ) : (
        <p className="text-base text-navy">{t('repair.noPractice')}</p>
      )}

      <div className="flex flex-wrap gap-3">
        {!question || state === 'solved' ? (
          <Link to="/retry" className={BTN_PRIMARY}>
            {t('repair.toRetry')}
          </Link>
        ) : (
          <Link to="/retry" className="btn-quiet">
            {t('repair.skipToRetry')}
          </Link>
        )}
      </div>
    </div>
  );
}

/** Gap step for the root concept: prepared steps when the content has them, else `GapStep`. */
export function Repair() {
  const { t, lang: uiLang } = useI18n();
  const content = useContent();
  const session = useSession();
  const { state } = session;
  const navigate = useNavigate();
  const ids = useId();

  if (content.status === 'loading')
    return (
      <div className="flow">
        <p role="status">{t('content.loading')}</p>
      </div>
    );
  if (content.status === 'error')
    return (
      <div className="flow">
        <p role="alert">{t('content.error')}</p>
      </div>
    );

  const { index } = content;
  const d = state.diagnosis;
  if (d === null || d.outcome === 'unknown') return <NoNextStep diagnosis={d} />;

  const thinkLang = state.thinkLang ?? state.classLang;
  const lang = repairLanguage(d, thinkLang, state.classLang);
  const langs = [lang, state.classLang, thinkLang, uiLang];
  const rootConcept = d.root ? index.concepts.get(d.root) : undefined;
  const rootShown = rootConcept
    ? shown(index.content, rootConcept.name, rootConcept.translation_status, [uiLang, ...langs])
    : null;
  const rootName = rootShown?.text ?? (d.root ? conceptName(index, d.root, uiLang).text : '');
  const repair = d.root ? index.repairs.get(d.root) : undefined;
  const practice = d.root ? freshQuestion(index, d.root, state.answers) : undefined;
  // The practice question's language: the class language for fallback 2, else the repair one.
  const practiceLang = practice?.inClass ? state.classLang : lang;
  const statementLangs = [thinkLang, state.classLang, 'en'];
  // The language the official statement is actually shown in (it falls back when missing).
  const shownLang =
    (rootConcept
      ? shown(
          index.content,
          statementText(rootConcept),
          rootConcept.translation_status,
          statementLangs,
        )?.lang
      : undefined) ?? lang;
  const showLanguageNote = languageBarrierLikely(d) && thinkLang !== state.classLang;

  const header = (
    <header className="flex flex-col gap-3">
      <h1 id={`${ids}-title`} className="page-title">
        {t('repair.title', { concept: rootName })}
      </h1>
      {rootShown?.auto ? <p className="-mt-2 text-sm text-slate">{t('translation.auto')}</p> : null}
      {showLanguageNote ? (
        <p className="flex flex-wrap items-center gap-4 rounded-2xl border-s-4 border-coral bg-white p-4 text-base text-navy">
          <span>
            {practiceLang === shownLang
              ? t('repair.languageNote', { language: languageName(shownLang, uiLang) })
              : t('repair.languageNoteSplit', {
                  statement: languageName(shownLang, uiLang),
                  question: languageName(practiceLang, uiLang),
                })}
          </span>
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
        <section aria-labelledby={`${ids}-title`} className="flow step-enter">
          {header}
          <Link to="/retry" className={`${BTN_PRIMARY} self-start`}>
            {t('repair.toRetry')}
          </Link>
        </section>
      );
    }
    return (
      <section aria-labelledby={`${ids}-title`} className="flow step-enter">
        {header}
        <GapStep
          index={index}
          concept={index.concepts.get(d.root)}
          question={practice?.question}
          textLangs={practice?.inClass ? [state.classLang, ...langs] : langs}
          statementLangs={statementLangs}
        />
      </section>
    );
  }

  const total = repair.steps.length;
  const stepIndex = Math.min(state.repairStep, total);
  const step = repair.steps[stepIndex];

  return (
    <section aria-labelledby={`${ids}-title`} className="flow step-enter">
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
          <p role="status" className="text-lg text-navy">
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
