import { useEffect, useId, useLayoutEffect, useState } from 'react';
import { Navigate, useNavigate } from 'react-router';
import { AnswerInput } from '../components/AnswerInput';
import { FlowPage } from '../components/FlowPage';
import { FlowError, FlowLoading } from '../components/FlowStates';
import { MathText } from '../components/MathText';
import { ProgressDots } from '../components/ProgressDots';
import { SourceCredit } from '../components/SourceCredit';
import { TrailLoader } from '../components/TrailLoader';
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

  if (content.status === 'loading') return <FlowLoading stage={2} text={t('content.loading')} />;
  if (content.status === 'error') return <FlowError stage={2} message={t('content.error')} />;
  if (state.entryId === null) return <Navigate to="/start" replace />;
  if (finished || currentAsk === null)
    return <FlowLoading stage={2} text={t('diagnosis.finishing')} />;
  if (waiting) {
    return (
      <FlowPage
        stage={2}
        compact
        titleId={`${ids}-wait`}
        title={t('diagnosis.title')}
        band={
          <>
            <TrailLoader tone="navy" text={t('diagnosis.preparing')} />
            <p className="text-base text-navy-tint">
              {t('diagnosis.preparingCount', { done: preparing.done, total: preparing.total })}
            </p>
            <button
              type="button"
              onClick={() => {
                setSkipped(true);
              }}
              className="btn-on-navy self-start"
            >
              {t('diagnosis.startNow')}
            </button>
          </>
        }
      />
    );
  }

  const question = content.index.questions.get(currentAsk.questionId);
  if (!question) return <FlowError stage={2} message={t('content.error')} />;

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
    <FlowPage
      stage={2}
      compact
      labelledBy={`${ids}-q`}
      title={t('diagnosis.title')}
      lead={t('diagnosis.intro')}
      band={
        <ProgressDots
          tone="navy"
          answered={state.answers.length}
          max={MAX_QUESTIONS}
          label={t('diagnosis.progress', { n })}
        />
      }
    >
      <article
        key={askKey}
        className="card step-enter relative flex flex-col gap-6 overflow-hidden"
      >
        {languageCheck ? (
          <span aria-hidden="true" className="absolute inset-x-0 top-0 h-1 rounded-full bg-coral" />
        ) : null}
        {text ? (
          <div className="flex flex-col gap-3">
            <p className="flex flex-wrap items-center gap-2 text-sm font-medium">
              {languageCheck ? (
                <span className="chip bg-coral/15 text-coral-ink">
                  {t('diagnosis.sameInYours', { language: languageName(text.lang, uiLang) })}
                </span>
              ) : (
                <span className="chip bg-mist text-navy">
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
        <div className="-mt-2 border-t border-mist pt-4">
          <button
            type="button"
            onClick={() => {
              session.answer(ask, '', false);
            }}
            className="btn-secondary min-h-11"
          >
            {t('diagnosis.dontKnow')}
          </button>
        </div>
      </article>
    </FlowPage>
  );
}

export default Diagnosis;
