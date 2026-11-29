import { useId, useState } from 'react';
import { Link, Navigate } from 'react-router';
import { MathText } from '../components/MathText';
import { SourceCredit } from '../components/SourceCredit';
import { useContent } from '../content/ContentProvider';
import { localized } from '../content/load';
import { isMachineText, shown as shownText, withStatus } from '../content/machine';
import { textFor } from '../api/prefetch';
import { useI18n } from '../i18n/useT';
import { textDirection } from '../lib/dir';
import { useSession } from '../state/session';
import { languageName } from './flow';

/** The exercise that went wrong, before the questions start. */
export function Exercise() {
  const { t, lang: uiLang } = useI18n();
  const content = useContent();
  const { state } = useSession();
  const ids = useId();
  const [showThink, setShowThink] = useState(false);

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

  const entry = state.entryId ? content.index.entries.get(state.entryId) : undefined;
  if (!entry) return <Navigate to="/start" replace />;

  const thinkLang = state.thinkLang ?? state.classLang;
  const classText = localized(entry.text, state.classLang, entry.class_language, 'en');
  // Prepared text, or a cached machine translation (fetched after the start screen).
  const thinkText =
    thinkLang !== state.classLang
      ? withStatus(textFor(entry.text, entry.id, [thinkLang]), entry.translation_status)
      : null;
  const shown = showThink && thinkText ? thinkText : classText;
  const other = showThink ? classText : thinkText;

  const shownAuto =
    showThink && thinkText
      ? thinkText.auto
      : classText
        ? isMachineText(content.index.content, entry.translation_status, classText.lang)
        : false;

  // A failed answer is shown only when the entry itself carries one (`attempt`); it is never
  // borrowed from another item.
  const attempt = entry.attempt ?? null;
  const problem = state.problemText?.trim() ?? '';
  // Why this exercise: a sample on the concept the learner's problem was placed on.
  const concept = content.index.concepts.get(entry.concept);
  const conceptName = concept
    ? shownText(content.index.content, concept.name, concept.translation_status, [
        uiLang,
        thinkLang,
        state.classLang,
      ])
    : null;

  return (
    <div className="flow step-enter">
      <header className="flex flex-col gap-3">
        <h1 id={`${ids}-title`} className="page-title">
          {t('exercise.title')}
        </h1>
        <p className="lead">
          {conceptName ? t('exercise.sample', { concept: conceptName.text }) : t('exercise.intro')}
        </p>
      </header>

      {problem !== '' ? (
        <figure className="flex flex-col gap-2">
          <figcaption className="text-sm font-medium text-slate">
            {t('exercise.yourWords')}
          </figcaption>
          <blockquote
            dir="auto"
            className="border-s-2 border-mist ps-4 text-base leading-relaxed whitespace-pre-line text-slate"
          >
            {problem}
          </blockquote>
        </figure>
      ) : null}

      <article
        aria-labelledby={`${ids}-title`}
        className="flex flex-col gap-5 rounded-3xl border-2 border-navy bg-white p-5 sm:p-7"
      >
        {shown ? (
          <div className="flex flex-col gap-2">
            <p className="text-sm font-medium text-slate">
              {languageName(shown.lang, uiLang)}
              {shownAuto ? ` (${t('translation.auto')})` : null}
            </p>
            <p
              lang={shown.lang}
              dir={textDirection(shown.lang)}
              className="text-step-1 leading-relaxed text-navy"
              aria-live="polite"
            >
              <MathText text={shown.text} />
            </p>
            <SourceCredit source={entry.source} auto={shownAuto} />
          </div>
        ) : null}
        {other && thinkText ? (
          <button
            type="button"
            onClick={() => {
              setShowThink((v) => !v);
            }}
            className="btn-secondary self-start"
          >
            {t('exercise.showIn', { language: languageName(other.lang, uiLang) })}
          </button>
        ) : null}

        {attempt !== null ? (
          <div className="flex flex-col gap-2 rounded-2xl bg-cloud p-4">
            <p className="text-sm font-medium text-slate">{t('exercise.attempt')}</p>
            <p dir="ltr" className="self-start text-step-2 text-navy">
              <MathText text={`$${attempt}$`} />
            </p>
            <p className="text-base text-navy">{t('exercise.attemptNote')}</p>
          </div>
        ) : null}
      </article>

      <div className="flex flex-wrap items-center gap-4">
        <Link to="/diagnosis" className="btn-primary min-h-14 px-8 text-lg">
          {t('exercise.findNextStep')}
        </Link>
        <Link to="/start" className="btn-quiet">
          {t('exercise.back')}
        </Link>
      </div>
    </div>
  );
}

export default Exercise;
