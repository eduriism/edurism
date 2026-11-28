import { useEffect, useId, useRef, useState } from 'react';
import { Link, useNavigate } from 'react-router';
import { AnswerInput } from '../components/AnswerInput';
import { MathText } from '../components/MathText';
import { useContent } from '../content/ContentProvider';
import { useI18n } from '../i18n/useT';
import { isCorrect } from '../lib/answer';
import { textDirection } from '../lib/dir';
import { useSession } from '../state/session';
import { SourceCredit } from '../components/SourceCredit';
import { isMachineText } from '../content/machine';
import { BTN_PRIMARY, BTN_SECONDARY, languageName, pickText, retryAnswer } from './flow';

type RetryState = 'open' | 'notYet' | 'solved';

/** The original entry exercise again, in the class language. */
export function Retry() {
  const { t, lang: uiLang } = useI18n();
  const content = useContent();
  const session = useSession();
  const { state } = session;
  const navigate = useNavigate();
  const ids = useId();
  const [status, setStatus] = useState<RetryState>('open');
  const successRef = useRef<HTMLHeadingElement>(null);

  useEffect(() => {
    if (status === 'solved') successRef.current?.focus();
  }, [status]);

  if (content.status === 'loading') return <p role="status">{t('content.loading')}</p>;
  if (content.status === 'error') return <p role="alert">{t('content.error')}</p>;

  const { index } = content;
  const entry = state.entryId ? index.entries.get(state.entryId) : undefined;
  if (!entry) {
    return (
      <section className="flex flex-col gap-4">
        <p>{t('result.noDiagnosis')}</p>
        <Link to="/" className={`${BTN_PRIMARY} self-start`}>
          {t('result.startLink')}
        </Link>
      </section>
    );
  }

  const classLang = state.classLang;
  const text = pickText(entry.text, classLang, entry.class_language);
  // Graded against the entry's own answer (v2); older content falls back to its first question.
  const answer = retryAnswer(index, entry);
  const auto = text ? isMachineText(index.content, entry.translation_status, text.lang) : false;
  const outcome = state.diagnosis?.outcome ?? 'none';

  function startOver() {
    session.reset();
    void navigate('/');
  }

  return (
    <section aria-labelledby={`${ids}-title`} className="flex flex-col gap-6">
      <header className="flex flex-col gap-2">
        <h1 id={`${ids}-title`} className="text-2xl font-bold text-ink sm:text-3xl">
          {t('retry.title')}
        </h1>
        <p className="text-base text-ink">
          {t('retry.intro', { language: languageName(text?.lang ?? classLang, uiLang) })}
        </p>
      </header>

      <article className="flex flex-col gap-4 rounded-xl border-2 border-line bg-surface-raised p-4 sm:p-6">
        {text ? (
          <p lang={text.lang} dir={textDirection(text.lang)} className="text-lg text-ink">
            <MathText text={text.text} />
          </p>
        ) : null}
        {auto ? <p className="-mt-2 text-sm text-ink-muted">{t('translation.auto')}</p> : null}
        <SourceCredit source={entry.source} auto={auto} />

        {answer === undefined ? (
          <p role="alert">{t('retry.noExercise')}</p>
        ) : status === 'solved' ? (
          <div className="flex flex-col gap-3 rounded-lg border-s-4 border-success bg-success/10 p-4">
            <h2 ref={successRef} tabIndex={-1} className="text-2xl font-bold text-success">
              {t('retry.success.title')}
            </h2>
            <p className="text-base text-ink">{t('retry.success.body')}</p>
            <button type="button" onClick={startOver} className={`${BTN_PRIMARY} self-start`}>
              {t('retry.startOver')}
            </button>
          </div>
        ) : (
          <>
            <AnswerInput
              label={t('retry.yourAnswer')}
              onSubmit={(raw) => {
                setStatus(isCorrect(raw, answer) === true ? 'solved' : 'notYet');
              }}
            />
            <div aria-live="polite" className="flex flex-col gap-3">
              {status === 'notYet' ? (
                <>
                  <p className="text-base text-ink">{t('retry.notYet')}</p>
                  <div className="flex flex-wrap gap-3">
                    {outcome === 'concept' ? (
                      <Link to="/repair" className={BTN_SECONDARY}>
                        {t('retry.backToRepair')}
                      </Link>
                    ) : null}
                    {outcome === 'language' ||
                    (state.diagnosis?.blockingTermIds.length ?? 0) > 0 ? (
                      <Link to="/words" className={BTN_SECONDARY}>
                        {t('retry.backToWords')}
                      </Link>
                    ) : null}
                  </div>
                </>
              ) : null}
            </div>
          </>
        )}
      </article>
    </section>
  );
}

export default Retry;
