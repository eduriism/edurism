import { useEffect, useId, useRef, useState } from 'react';
import { Link, useNavigate } from 'react-router';
import { AnswerInput } from '../components/AnswerInput';
import { Sprout } from '../components/brand/Sprout';
import { FlowPage } from '../components/FlowPage';
import { FlowError, FlowLoading } from '../components/FlowStates';
import { MathText } from '../components/MathText';
import { useContent } from '../content/ContentProvider';
import { useI18n } from '../i18n/useT';
import { isCorrect } from '../lib/answer';
import { textDirection } from '../lib/dir';
import { useSession } from '../state/session';
import { NoNextStep } from '../components/NoNextStep';
import { SourceCredit } from '../components/SourceCredit';
import { isMachineText } from '../content/machine';
import { BTN_SECONDARY, languageName, pickText, retryAnswer } from './flow';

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
  // Wrong tries so far: a new key re-announces "Not yet" on every wrong answer.
  const [tries, setTries] = useState(0);
  const successRef = useRef<HTMLHeadingElement>(null);

  useEffect(() => {
    if (status === 'solved') successRef.current?.focus();
  }, [status]);

  if (content.status === 'loading') return <FlowLoading stage={3} text={t('content.loading')} />;
  if (content.status === 'error') return <FlowError stage={3} message={t('content.error')} />;

  const { index } = content;
  const entry = state.entryId ? index.entries.get(state.entryId) : undefined;
  if (!entry || state.diagnosis === null || state.diagnosis.outcome === 'unknown')
    return <NoNextStep diagnosis={state.diagnosis} />;

  const classLang = state.classLang;
  const text = pickText(entry.text, classLang, entry.class_language);
  // Graded against the entry's own answer (v2 entries always carry one).
  const answer = retryAnswer(entry);
  const auto = text ? isMachineText(index.content, entry.translation_status, text.lang) : false;
  const outcome = state.diagnosis.outcome;

  function startOver() {
    session.reset();
    void navigate('/start');
  }

  return (
    <FlowPage
      stage={3}
      titleId={`${ids}-title`}
      title={t('retry.title')}
      lead={t('retry.intro', { language: languageName(text?.lang ?? classLang, uiLang) })}
    >
      <article className="card flex flex-col gap-5">
        {text ? (
          <p
            lang={text.lang}
            dir={textDirection(text.lang)}
            className="text-step-1 leading-relaxed text-navy sm:text-step-2"
          >
            <MathText text={text.text} />
          </p>
        ) : null}
        {text ? (
          <div className="-mt-2 flex flex-col gap-1">
            {auto ? <p className="text-sm text-slate">{t('translation.auto')}</p> : null}
            <SourceCredit source={entry.source} auto={auto} />
          </div>
        ) : null}

        {answer === undefined ? (
          <p role="alert">{t('retry.noExercise')}</p>
        ) : status === 'solved' ? (
          <div className="on-navy step-enter flex flex-col items-start gap-3 rounded-3xl bg-navy p-6 text-cloud sm:p-8">
            <Sprout grow className="size-20" />
            <h2
              ref={successRef}
              tabIndex={-1}
              className="text-step-2 font-semibold text-cloud focus:outline-none"
            >
              {t('retry.success.title')}
            </h2>
            <p className="text-base text-cloud">{t('retry.success.body')}</p>
            <button
              type="button"
              onClick={startOver}
              className="btn-lime mt-2 min-h-14 self-start px-8 text-lg"
            >
              {t('retry.startOver')}
            </button>
          </div>
        ) : (
          <>
            <AnswerInput
              label={t('retry.yourAnswer')}
              onSubmit={(raw) => {
                const ok = isCorrect(raw, answer) === true;
                setStatus(ok ? 'solved' : 'notYet');
                if (!ok) setTries((n) => n + 1);
              }}
            />
            <div aria-live="polite" className="flex flex-col gap-3">
              {status === 'notYet' ? (
                <>
                  <p key={tries} className="text-base text-navy" data-try={tries}>
                    {t('retry.notYet')}
                  </p>
                  <div className="flex flex-wrap gap-3">
                    {outcome === 'concept' ? (
                      <Link to="/repair" className={BTN_SECONDARY}>
                        {t('retry.backToRepair')}
                      </Link>
                    ) : null}
                    {outcome === 'language' || state.diagnosis.blockingTermIds.length > 0 ? (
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
    </FlowPage>
  );
}

export default Retry;
