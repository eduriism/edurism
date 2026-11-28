import { useEffect, useId, useRef, useState, type SubmitEvent } from 'react';
import { useNavigate } from 'react-router';
import { submitProblem } from '../api/intake';
import { LanguagePicker } from '../components/LanguagePicker';
import { MathText } from '../components/MathText';
import { useContent } from '../content/ContentProvider';
import { localized } from '../content/load';
import type { MessageKey } from '../i18n/translate';
import { useI18n } from '../i18n/useT';
import { textDirection } from '../lib/dir';
import { useSession } from '../state/session';

/** Prepared languages, listed first while the search is empty. */
const PINNED = ['de', 'en', 'tr', 'es'] as const;

type Notice = null | 'unavailable' | 'no_topic' | 'too_vague';

const NOTICE_KEYS: Record<Exclude<Notice, null>, MessageKey> = {
  unavailable: 'start.notice.unavailable',
  no_topic: 'start.notice.noTopic',
  too_vague: 'start.notice.tooVague',
};

/**
 * Start: the learner describes the problem they're stuck on and their two languages.
 * The free text goes to the backend (TODO, see api/intake.ts), which picks the starting point
 * for the diagnosis. Until that exists, the learner picks the closest example.
 */
export function Start() {
  const { t, lang: uiLang, setLang } = useI18n();
  const content = useContent();
  const session = useSession();
  const { state } = session;
  const navigate = useNavigate();
  const ids = useId();

  const [problem, setProblemText] = useState(state.problemText ?? '');
  const [think, setThink] = useState<string | null>(state.thinkLang);
  const [cls, setCls] = useState<string>(state.classLang);
  const [submitted, setSubmitted] = useState(false);
  const [sending, setSending] = useState(false);
  const [notice, setNotice] = useState<Notice>(null);
  const [exampleNeedsLang, setExampleNeedsLang] = useState(false);
  const examplesRef = useRef<HTMLHeadingElement>(null);

  useEffect(() => {
    if (notice !== null) examplesRef.current?.focus();
  }, [notice]);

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
  const entries = index.content.entries;
  const thinkMissing = submitted && think === null;
  const problemMissing = submitted && problem.trim() === '';

  function begin(entryId: string, problemText: string | null) {
    if (think === null) return;
    session.setLanguages(think, cls);
    session.setProblem(problemText);
    session.chooseEntry(entryId);
    void navigate('/exercise');
  }

  async function onSubmit(e: SubmitEvent<HTMLFormElement>) {
    e.preventDefault();
    setSubmitted(true);
    if (think === null || problem.trim() === '' || sending) return;
    setSending(true);
    setNotice(null);
    session.setProblem(problem.trim());
    const result = await submitProblem({
      problem: problem.trim(),
      thinkLang: think,
      classLang: cls,
    });
    setSending(false);
    if (result.status === 'matched' && index.entries.has(result.entryId)) {
      begin(result.entryId, problem.trim());
    } else if (result.status === 'unclear') {
      setNotice(result.reason);
    } else {
      // TODO(backend): once POST /intake is live this is only the network-error path.
      setNotice('unavailable');
    }
  }

  return (
    <div className="flow step-enter">
      <header className="flex flex-col gap-3">
        <h1 id={`${ids}-title`} className="page-title">
          {t('start.title')}
        </h1>
        <p className="lead">{t('start.intro')}</p>
      </header>

      <form
        onSubmit={(e) => void onSubmit(e)}
        noValidate
        aria-labelledby={`${ids}-title`}
        className="flex flex-col gap-8"
      >
        <div className="flex flex-col gap-2">
          <label htmlFor={`${ids}-problem`} className="text-lg font-semibold text-navy">
            {t('start.problem.label')}
          </label>
          <p id={`${ids}-problem-hint`} className="text-base text-slate">
            {t('start.problem.hint')}
          </p>
          <textarea
            id={`${ids}-problem`}
            rows={5}
            value={problem}
            dir="auto"
            placeholder={t('start.problem.placeholder')}
            aria-invalid={problemMissing}
            aria-describedby={`${ids}-problem-hint${problemMissing ? ` ${ids}-problem-error` : ''}`}
            onChange={(e) => {
              setProblemText(e.target.value);
            }}
            className="field mt-1 min-h-36 resize-y leading-relaxed"
          />
          {problemMissing ? (
            <p id={`${ids}-problem-error`} role="alert" className="text-base text-coral-ink">
              {t('start.problem.missing')}
            </p>
          ) : null}
        </div>

        <div className="flex flex-col gap-1">
          <LanguagePicker
            label={t('onboarding.thinkLang.label')}
            hint={t('onboarding.thinkLang.hint')}
            placeholder={t('onboarding.lang.placeholder')}
            noResultsText={t('onboarding.lang.noResults')}
            uiLang={uiLang}
            value={think}
            pinned={PINNED}
            onChange={(code) => {
              setThink(code);
              // Show the app in the learner's own language when we have it (falls back to English).
              setLang(code);
            }}
          />
          {thinkMissing ? (
            <p role="alert" className="text-base text-coral-ink">
              {t('onboarding.thinkLang.missing')}
            </p>
          ) : null}
        </div>

        <LanguagePicker
          label={t('onboarding.classLang.label')}
          hint={t('onboarding.classLang.hint')}
          placeholder={t('onboarding.lang.placeholder')}
          noResultsText={t('onboarding.lang.noResults')}
          uiLang={uiLang}
          value={cls}
          pinned={PINNED}
          onChange={setCls}
        />

        <div className="flex flex-col items-start gap-3">
          <button type="submit" className="btn-primary min-h-14 px-8 text-lg" disabled={sending}>
            {sending ? t('start.sending') : t('start.submit')}
          </button>
          <p className="text-sm text-slate">{t('landing.privacy')}</p>
        </div>
      </form>

      <section
        aria-labelledby={`${ids}-examples`}
        className="flex flex-col gap-4 border-t border-mist pt-8"
      >
        {notice ? (
          <p
            role="status"
            className="rounded-xl border-s-4 border-coral bg-white px-4 py-3 text-base text-navy"
          >
            {t(NOTICE_KEYS[notice])}
          </p>
        ) : null}
        <div className="flex flex-col gap-1">
          <h2
            id={`${ids}-examples`}
            ref={examplesRef}
            tabIndex={-1}
            className="text-step-1 font-semibold text-navy"
          >
            {t('start.examples.title')}
          </h2>
          <p className="text-base text-slate">{t('start.examples.hint')}</p>
        </div>
        {exampleNeedsLang && think === null ? (
          <p role="alert" className="text-base text-coral-ink">
            {t('onboarding.thinkLang.missing')}
          </p>
        ) : null}
        <ul className="flex flex-col gap-3">
          {entries.map((entry) => {
            const concept = index.concepts.get(entry.concept);
            const name = concept ? localized(concept.name, uiLang, think ?? '', cls, 'en') : null;
            const text = localized(
              entry.text,
              think ?? '',
              uiLang,
              cls,
              entry.class_language,
              'en',
            );
            return (
              <li key={entry.id}>
                <button
                  type="button"
                  aria-labelledby={name ? `${ids}-ex-${entry.id}` : undefined}
                  aria-describedby={text ? `${ids}-ex-${entry.id}-text` : undefined}
                  onClick={() => {
                    if (think === null) {
                      setExampleNeedsLang(true);
                      return;
                    }
                    begin(entry.id, null);
                  }}
                  className="group flex w-full flex-col items-start gap-1 rounded-2xl border-2 border-mist bg-white px-5 py-4 text-start transition-colors hover:border-navy"
                >
                  {name ? (
                    <span
                      id={`${ids}-ex-${entry.id}`}
                      lang={name.lang}
                      dir={textDirection(name.lang)}
                      className="font-semibold text-navy"
                    >
                      {name.text}
                    </span>
                  ) : null}
                  {text ? (
                    <span
                      id={`${ids}-ex-${entry.id}-text`}
                      lang={text.lang}
                      dir={textDirection(text.lang)}
                      className="text-base leading-relaxed text-slate"
                    >
                      <MathText text={text.text} />
                    </span>
                  ) : null}
                </button>
              </li>
            );
          })}
        </ul>
      </section>
    </div>
  );
}

export default Start;
