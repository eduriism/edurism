import { useEffect, useId, useLayoutEffect, useState, type ReactNode } from 'react';
import { Navigate, useNavigate } from 'react-router';
import { AnswerInput } from '../components/AnswerInput';
import { MathText } from '../components/MathText';
import { ProgressDots } from '../components/ProgressDots';
import { SourceCredit } from '../components/SourceCredit';
import { shown, withStatus } from '../content/machine';
import { useContent } from '../content/ContentProvider';
import { textFor } from '../api/prefetch';
import { useI18n } from '../i18n/useT';
import { isCorrect } from '../lib/answer';
import { textDirection } from '../lib/dir';
import { useSession } from '../state/session';
import { languageName } from './flow';

/** Engine stop rule: at most 12 questions (CLAUDE.md → Engine). */
const MAX_QUESTIONS = 12;

/**
 * Longest wait, before the first question, for think-language translations that are still on
 * their way (F8). After this the diagnosis starts with whatever arrived; the rest can still join
 * between questions. The learner can also start right away.
 */
export const PREPARE_CAP_MS = 8000;

/** One diagnosis question per screen. No AI calls here: everything comes from static content. */
export function Diagnosis() {
  const { t, lang: uiLang } = useI18n();
  const content = useContent();
  const session = useSession();
  const { state, currentAsk } = session;
  const navigate = useNavigate();
  const ids = useId();

  const ready = content.status === 'ready';
  const finished =
    ready && state.entryId !== null && (state.diagnosis !== null || currentAsk === null);
  const askKey = currentAsk ? `${currentAsk.questionId}|${currentAsk.lang}` : 'none';

  // Short "preparing your language" wait (never longer than PREPARE_CAP_MS from here).
  const [capReached, setCapReached] = useState(false);
  const [skipped, setSkipped] = useState(false);
  useEffect(() => {
    const timer = setTimeout(() => {
      setCapReached(true);
    }, PREPARE_CAP_MS);
    return () => {
      clearTimeout(timer);
    };
  }, []);
  const { preparing, beginDiagnosis } = session;
  const waiting = preparing !== null && !capReached && !skipped;
  const showsQuestion = ready && state.entryId !== null && !finished && currentAsk !== null;

  // Once a question is on screen, its question set is fixed until it is answered.
  useLayoutEffect(() => {
    if (showsQuestion && !waiting) beginDiagnosis();
  }, [showsQuestion, waiting, beginDiagnosis]);

  useEffect(() => {
    // Nothing could be asked ('unknown'): there is nothing to reflect on, go to the result.
    if (finished)
      void navigate(state.diagnosis?.outcome === 'unknown' ? '/result' : '/reflect', {
        replace: true,
      });
  }, [finished, navigate, state.diagnosis?.outcome]);

  const wrap = (node: ReactNode) => <div className="flow">{node}</div>;
  if (content.status === 'loading') return wrap(<p role="status">{t('content.loading')}</p>);
  if (content.status === 'error') return wrap(<p role="alert">{t('content.error')}</p>);
  if (state.entryId === null) return <Navigate to="/start" replace />;
  if (finished || currentAsk === null)
    return wrap(
      <p role="status" className="lead">
        {t('diagnosis.finishing')}
      </p>,
    );
  if (waiting) {
    return (
      <section aria-labelledby={`${ids}-wait`} className="flow">
        <h1 id={`${ids}-wait`} className="page-title">
          {t('diagnosis.title')}
        </h1>
        <div className="flex flex-col gap-2">
          <p role="status" className="lead text-navy">
            {t('diagnosis.preparing')}
          </p>
          <p className="text-base text-slate">
            {t('diagnosis.preparingCount', { done: preparing.done, total: preparing.total })}
          </p>
        </div>
        <button
          type="button"
          onClick={() => {
            setSkipped(true);
          }}
          className="btn-secondary self-start"
        >
          {t('diagnosis.startNow')}
        </button>
      </section>
    );
  }

  const question = content.index.questions.get(currentAsk.questionId);
  if (!question) return wrap(<p role="alert">{t('content.error')}</p>);

  const thinkLang = state.thinkLang ?? state.classLang;
  const askLang = currentAsk.lang === 'think' ? thinkLang : state.classLang;
  // Engine only offers "think" when the text exists; the fallbacks are a safety net.
  // A think-language text may be a cached machine translation (fetched after the start screen).
  const text = withStatus(
    textFor(question.text, question.id, [askLang, state.classLang, 'en']),
    question.translation_status,
  );
  const ask = currentAsk;
  const n = state.answers.length + 1;
  // The language check: the same question again, now in the learner's own language.
  // "Same question" only when this question really was asked in the class language before.
  const languageCheck =
    currentAsk.lang === 'think' &&
    thinkLang !== state.classLang &&
    state.answers.some((a) => a.ask.questionId === currentAsk.questionId && a.ask.lang === 'class');

  // Why this question: a short sample on one concept of the learner's map.
  const concept = content.index.concepts.get(question.concept);
  const conceptName = concept
    ? shown(content.index.content, concept.name, concept.translation_status, [
        uiLang,
        thinkLang,
        state.classLang,
      ])
    : null;

  function submit(raw: string) {
    session.answer(ask, raw, isCorrect(raw, question?.answer ?? '') === true);
  }

  return (
    <section aria-labelledby={`${ids}-q`} className="flow">
      <header className="flex flex-col gap-5">
        <div className="flex flex-col gap-1">
          <h1 className="text-step-1 font-semibold text-navy">{t('diagnosis.title')}</h1>
          <p className="text-base text-slate">{t('diagnosis.intro')}</p>
        </div>
        <ProgressDots
          answered={state.answers.length}
          max={MAX_QUESTIONS}
          label={t('diagnosis.progress', { n })}
        />
      </header>

      <article key={askKey} className="step-enter flex flex-col gap-6">
        {text ? (
          <div className="flex flex-col gap-3">
            <p className="flex flex-wrap items-center gap-2 text-sm font-medium">
              {languageCheck ? (
                <span className="rounded-full bg-coral/15 px-3 py-1 text-coral-ink">
                  {t('diagnosis.sameInYours', { language: languageName(text.lang, uiLang) })}
                </span>
              ) : (
                <span className="rounded-full bg-mist px-3 py-1 text-navy">
                  {t('diagnosis.inLanguage', { language: languageName(text.lang, uiLang) })}
                </span>
              )}
              {text.auto ? <span className="text-slate">{t('translation.auto')}</span> : null}
            </p>
            {conceptName ? (
              <p className="text-sm text-slate">
                {t('diagnosis.sample', { concept: conceptName.text })}
              </p>
            ) : null}
            <h2
              id={`${ids}-q`}
              lang={text.lang}
              dir={textDirection(text.lang)}
              className="text-step-2 leading-snug font-normal text-navy"
            >
              <MathText text={text.text} />
            </h2>
            <SourceCredit source={question.source} auto={text.auto} />
          </div>
        ) : null}

        <AnswerInput
          key={askKey}
          label={t('diagnosis.answerLabel')}
          submitLabel={t('diagnosis.submit')}
          // eslint-disable-next-line jsx-a11y/no-autofocus -- each question screen starts in the answer field
          autoFocus
          onSubmit={(raw) => {
            submit(raw);
          }}
        />
        <button
          type="button"
          onClick={() => {
            session.answer(ask, '', false);
          }}
          className="btn-quiet -mt-4 self-start"
        >
          {t('diagnosis.dontKnow')}
        </button>
      </article>
    </section>
  );
}

export default Diagnosis;
