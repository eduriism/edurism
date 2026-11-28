import { useId } from 'react';
import { Link } from 'react-router';
import { TermCard } from '../components/TermCard';
import { useContent } from '../content/ContentProvider';
import { localized } from '../content/load';
import { cachedKeyTerm } from '../api/prefetch';
import { useI18n } from '../i18n/useT';
import { useSession } from '../state/session';
import {
  BTN_PRIMARY,
  BTN_SECONDARY,
  blockingTerms,
  keyTermIsMachine,
  languageName,
  pickText,
} from './flow';

/** The words that blocked the learner, with translations, then a retry in the class language. */
export function Words() {
  const { t, lang: uiLang } = useI18n();
  const content = useContent();
  const { state } = useSession();
  const ids = useId();

  if (content.status === 'loading') return <p role="status">{t('content.loading')}</p>;
  if (content.status === 'error') return <p role="alert">{t('content.error')}</p>;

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

  const classLang = state.classLang;
  const thinkLang = state.thinkLang ?? classLang;
  const classLangName = languageName(classLang, uiLang);
  const terms = blockingTerms(content.index, d.blockingTermIds);
  const fromRepair = d.outcome === 'concept';

  const retryLink = (
    <Link to="/retry" className={fromRepair ? BTN_SECONDARY : BTN_PRIMARY}>
      {t('words.toRetry', { language: classLangName })}
    </Link>
  );

  return (
    <section aria-labelledby={`${ids}-title`} className="flex flex-col gap-6">
      <header className="flex flex-col gap-2">
        <h1 id={`${ids}-title`} className="text-2xl font-bold text-ink sm:text-3xl">
          {t('words.title')}
        </h1>
        {terms.length > 0 ? (
          <p className="text-base text-ink">{t('words.intro', { language: classLangName })}</p>
        ) : null}
      </header>

      {terms.length > 0 ? (
        <ul className="grid grid-cols-1 gap-4 sm:grid-cols-2">
          {terms.map((kt) => {
            const term = pickText(kt.text, classLang) ?? { text: kt.id, lang: classLang };
            // Translation in the think language; English as a last resort if that's missing.
            // Unprepared think language: the key term from a cached machine translation (F8).
            const prepared = localized(kt.text, thinkLang);
            const machine = prepared
              ? null
              : cachedKeyTerm(content.index.content, kt.id, thinkLang);
            const translation =
              thinkLang !== term.lang
                ? (prepared ?? machine ?? (term.lang !== 'en' ? localized(kt.text, 'en') : null))
                : null;
            return (
              <li key={kt.id}>
                <TermCard
                  term={term}
                  termAuto={keyTermIsMachine(content.index, kt.id, term.lang)}
                  translation={translation}
                  translationLanguageName={
                    !translation
                      ? ''
                      : translation === machine ||
                          keyTermIsMachine(content.index, kt.id, translation.lang)
                        ? `${languageName(translation.lang, uiLang)} · ${t('translation.auto')}`
                        : languageName(translation.lang, uiLang)
                  }
                />
              </li>
            );
          })}
        </ul>
      ) : (
        <p className="text-base text-ink">{t('words.none')}</p>
      )}

      <div className="flex flex-wrap items-center gap-3">
        {fromRepair ? (
          <Link to="/repair" className={BTN_PRIMARY}>
            {t('words.backToRepair')}
          </Link>
        ) : null}
        {retryLink}
      </div>
    </section>
  );
}

export default Words;
