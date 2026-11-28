import { useId } from 'react';
import { useT } from '../i18n/useT';
import { textDirection } from '../lib/dir';

export interface TermCardProps {
  /** The word as it appears in the class language. */
  term: { text: string; lang: string };
  /** The word in the learner's think language, if we have it. */
  translation: { text: string; lang: string } | null;
  /** Already translated name of the translation's language. */
  translationLanguageName: string;
  /** The class-language word itself is a machine translation ("auto-translated"). */
  termAuto?: boolean;
}

/** One blocking word: term, translation and a short hint. */
export function TermCard({
  term,
  translation,
  translationLanguageName,
  termAuto = false,
}: TermCardProps) {
  const t = useT();
  const id = useId();
  return (
    <article
      aria-labelledby={`${id}-term`}
      className="flex flex-col gap-2 rounded-xl border-2 border-line bg-surface-raised p-4"
    >
      <h2
        id={`${id}-term`}
        lang={term.lang}
        dir={textDirection(term.lang)}
        className="text-xl font-bold text-ink"
      >
        {term.text}
      </h2>
      {termAuto ? <p className="-mt-1 text-xs text-ink-muted">{t('translation.auto')}</p> : null}
      {translation ? (
        <p className="flex flex-wrap items-baseline gap-x-2 text-lg text-ink">
          <span className="text-sm font-medium text-ink-muted">
            {t('words.translationIn', { language: translationLanguageName })}
          </span>
          <span
            lang={translation.lang}
            dir={textDirection(translation.lang)}
            className="font-semibold"
          >
            {translation.text}
          </span>
        </p>
      ) : null}
      <p className="text-base text-ink-muted">
        {translation
          ? t('words.hint', { term: term.text, translation: translation.text })
          : t('words.hintNoTranslation')}
      </p>
    </article>
  );
}

export default TermCard;
