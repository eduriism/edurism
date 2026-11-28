import { useEffect, useId, useLayoutEffect, useState } from 'react';
import { Navigate, useNavigate } from 'react-router';
import { AnswerInput } from '../components/AnswerInput';
import { MathText } from '../components/MathText';
import { SourceCredit } from '../components/SourceCredit';
import { ProgressDots } from '../components/ProgressDots';
import { useContent } from '../content/ContentProvider';
import { textFor } from '../api/prefetch';
import { useI18n } from '../i18n/useT';
import { isCorrect } from '../lib/answer';
import { textDirection } from '../lib/dir';
import { useSession } from '../state/session';

/** Engine stop rule: at most 12 questions (CLAUDE.md → Engine). */
const MAX_QUESTIONS = 12;

/**
 * Longest wait, before the first question, for think-language translations that are still on
 * their way (F8). After this the diagnosis starts with whatever arrived; the rest can still join
 * between questions. The learner can also start right away.
 */
export const PREPARE_CAP_MS = 8000;

function languageName(code: string, uiLang: string): string {
  try {
    return new Intl.DisplayNames([uiLang], { type: 'language' }).of(code) ?? code;
  } catch {
    return code;
  }
}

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
    if (finished) void navigate('/reflect', { replace: true });
  }, [finished, navigate]);

  if (content.status === 'loading') return <p role="status">{t('content.loading')}</p>;
  if (content.status === 'error') return <p role="alert">{t('content.error')}</p>;
  if (state.entryId === null) return <Navigate to="/" replace />;
  if (finished || currentAsk === null) return <p role="status">{t('diagnosis.finishing')}</p>;
  if (waiting) {
    return (
      <section aria-labelledby={`${ids}-wait`} className="flex flex-col gap-6">
        <h1 id={`${ids}-wait`} className="text-xl font-bold text-ink sm:text-2xl">
          {t('diagnosis.title')}
        </h1>
        <p role="status" className="text-base text-ink">
          {t('diagnosis.preparing')}
        </p>
        <p className="text-sm text-ink-muted">
          {t('diagnosis.preparingCount', { done: preparing.done, total: preparing.total })}
        </p>
        <button
          type="button"
          onClick={() => {
            setSkipped(true);
          }}
          className="min-h-11 self-start rounded-lg border-2 border-primary px-4 py-2 text-base font-semibold text-primary hover:bg-primary/10"
        >
          {t('diagnosis.startNow')}
        </button>
      </section>
    );
  }

  const question = content.index.questions.get(currentAsk.questionId);
  if (!question) return <p role="alert">{t('content.error')}</p>;

  const thinkLang = state.thinkLang ?? state.classLang;
  const askLang = currentAsk.lang === 'think' ? thinkLang : state.classLang;
  // Engine only offers "think" when the text exists; the fallbacks are a safety net.
  // A think-language text may be a cached machine translation (fetched after onboarding).
  const text = textFor(
    question.text,
    question.id,
    [askLang, state.classLang, 'en'],
    question.translation_status,
  );
  const ask = currentAsk;
  const n = state.answers.length + 1;

  function submit(raw: string) {
    session.answer(ask, raw, isCorrect(raw, question?.answer ?? '') === true);
  }

  return (
    <section aria-labelledby={`${ids}-q`} className="flex flex-col gap-6">
      <header className="flex flex-col gap-3">
        <h1 className="text-xl font-bold text-ink sm:text-2xl">{t('diagnosis.title')}</h1>
        <p className="text-base text-ink-muted">{t('diagnosis.intro')}</p>
        <ProgressDots
          answered={state.answers.length}
          max={MAX_QUESTIONS}
          label={t('diagnosis.progress', { n })}
        />
      </header>

      <article className="flex flex-col gap-5 rounded-xl border-2 border-line bg-surface-raised p-4 sm:p-6">
        {text ? (
          <>
            <p className="text-sm font-medium text-ink-muted">
              {t('diagnosis.inLanguage', { language: languageName(text.lang, uiLang) })}
              {text.auto ? ` · ${t('translation.auto')}` : null}
            </p>
            <h2
              id={`${ids}-q`}
              lang={text.lang}
              dir={textDirection(text.lang)}
              className="text-lg font-normal text-ink sm:text-xl"
            >
              <MathText text={text.text} />
            </h2>
            <SourceCredit source={question.source} auto={text.auto} />
          </>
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
          className="min-h-11 self-start rounded-lg border-2 border-line px-4 py-2 text-base font-semibold text-ink hover:border-primary"
        >
          {t('diagnosis.dontKnow')}
        </button>
      </article>
    </section>
  );
}

export default Diagnosis;
