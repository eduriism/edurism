import { useId, useState } from 'react';
import { Link, Navigate } from 'react-router';
import { MathText } from '../components/MathText';
import { SourceCredit } from '../components/SourceCredit';
import { useContent } from '../content/ContentProvider';
import { localized } from '../content/load';
import { isMachineText } from '../content/machine';
import { textFor } from '../api/prefetch';
import { useI18n } from '../i18n/useT';
import { textDirection } from '../lib/dir';
import { useSession } from '../state/session';

function languageName(code: string, uiLang: string): string {
  try {
    return new Intl.DisplayNames([uiLang], { type: 'language' }).of(code) ?? code;
  } catch {
    return code;
  }
}

export function Exercise() {
  const { t, lang: uiLang } = useI18n();
  const content = useContent();
  const { state } = useSession();
  const ids = useId();
  const [showThink, setShowThink] = useState(false);

  if (content.status === 'loading') return <p role="status">{t('content.loading')}</p>;
  if (content.status === 'error') return <p role="alert">{t('content.error')}</p>;

  const entry = state.entryId ? content.index.entries.get(state.entryId) : undefined;
  if (!entry) return <Navigate to="/" replace />;

  const thinkLang = state.thinkLang ?? state.classLang;
  const classText = localized(entry.text, state.classLang, entry.class_language, 'en');
  // Prepared text, or a cached machine translation (fetched after onboarding).
  const thinkText =
    thinkLang !== state.classLang
      ? textFor(entry.text, entry.id, [thinkLang], entry.translation_status)
      : null;
  const shown = showThink && thinkText ? thinkText : classText;
  const other = showThink ? classText : thinkText;
  const shownAuto =
    showThink && thinkText
      ? thinkText.auto
      : classText
        ? isMachineText(content.index.content, entry.translation_status, classText.lang)
        : false;

  // A failed answer to show: the entry's own `attempt`. Older content without sources had none;
  // there the first known mistake on the entry concept's first question stood in for it.
  // Sourced (v2) entries never borrow a mistake from another item.
  const attempt =
    entry.attempt ??
    (entry.source
      ? null
      : (content.index.questionsByConcept.get(entry.concept)?.[0]?.mistakes[0]?.answer ?? null));

  return (
    <section aria-labelledby={`${ids}-title`} className="flex flex-col gap-6">
      <h1 id={`${ids}-title`} className="text-2xl font-bold text-ink sm:text-3xl">
        {t('exercise.title')}
      </h1>
      <p className="-mt-3 text-base text-ink-muted">{t('exercise.intro')}</p>

      <article className="flex flex-col gap-4 rounded-xl border-2 border-line bg-surface-raised p-4 sm:p-6">
        {shown ? (
          <p
            lang={shown.lang}
            dir={textDirection(shown.lang)}
            className="text-lg text-ink"
            aria-live="polite"
          >
            <MathText text={shown.text} />
          </p>
        ) : null}
        {shownAuto ? <p className="-mt-2 text-sm text-ink-muted">{t('translation.auto')}</p> : null}
        <SourceCredit source={entry.source} auto={shownAuto} />
        {other && thinkText ? (
          <button
            type="button"
            onClick={() => {
              setShowThink((v) => !v);
            }}
            className="min-h-11 self-start rounded-lg border-2 border-primary px-4 py-2 text-base font-semibold text-primary hover:bg-primary/10"
          >
            {t('exercise.showIn', { language: languageName(other.lang, uiLang) })}
          </button>
        ) : null}

        {attempt !== null ? (
          <div className="flex flex-col gap-2 rounded-lg border-s-4 border-warn bg-surface p-3">
            <p className="text-sm font-semibold text-ink-muted">{t('exercise.attempt')}</p>
            <p dir="ltr" className="self-start font-mono text-xl text-ink">
              <MathText text={`$${attempt}$`} />
            </p>
            <p className="text-base text-ink">{t('exercise.attemptNote')}</p>
          </div>
        ) : null}
      </article>

      <div className="flex flex-wrap items-center gap-3">
        <Link
          to="/diagnosis"
          className="inline-flex min-h-11 items-center rounded-lg bg-primary px-6 py-2 text-base font-semibold text-surface-raised hover:bg-primary-strong"
        >
          {t('exercise.findNextStep')}
        </Link>
        <Link
          to="/"
          className="inline-flex min-h-11 items-center rounded-lg px-4 py-2 text-base font-semibold text-primary underline-offset-4 hover:underline"
        >
          {t('exercise.back')}
        </Link>
      </div>
    </section>
  );
}

export default Exercise;
