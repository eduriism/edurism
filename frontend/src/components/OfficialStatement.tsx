import { useState } from 'react';
import { displayStatement, shown, statementText } from '../content/machine';
import type { Concept, Content } from '../content/types';
import { useT } from '../i18n/useT';
import { textDirection } from '../lib/dir';
import { MathText } from './MathText';
import { SourceCredit } from './SourceCredit';

export interface OfficialStatementProps {
  content: Content;
  concept: Concept;
  /** Preferred languages, most wanted first (think language, class language, ...). */
  langs: readonly (string | null | undefined)[];
}

/**
 * The full official standard text of a concept ("what this step means"): in the best available
 * language with its `lang`, "auto-translated" when machine, the English original one click away,
 * and the source credit. Our short concept names are never presented as official text.
 * Renders nothing for concepts without a statement.
 */
export function OfficialStatement({ content, concept, langs }: OfficialStatementProps) {
  const t = useT();
  const [original, setOriginal] = useState(false);
  const text = statementText(concept);
  const best = shown(content, text, concept.translation_status, langs);
  if (!best) return null;
  const english =
    best.lang !== 'en' ? shown(content, text, concept.translation_status, ['en']) : null;
  const display = original && english ? english : best;
  const code = concept.source?.code;

  return (
    <div className="flex flex-col gap-3" data-testid="official-statement">
      <p className="text-sm font-medium text-slate">
        {t('statement.label')}
        {code ? (
          <>
            {' · '}
            <span dir="ltr">{code}</span>
          </>
        ) : null}
        {display.auto ? <span> · {t('translation.auto')}</span> : null}
      </p>
      <blockquote
        lang={display.lang}
        dir={textDirection(display.lang)}
        className="border-s-4 border-navy ps-4 text-lg leading-relaxed text-navy"
        aria-live="polite"
      >
        <MathText text={displayStatement(display.text)} />
      </blockquote>
      {english ? (
        <button
          type="button"
          aria-pressed={original}
          onClick={() => {
            setOriginal((v) => !v);
          }}
          className="btn-quiet self-start"
        >
          {original ? t('statement.showTranslation') : t('statement.showOriginal')}
        </button>
      ) : null}
      <p className="text-sm text-slate">{t('statement.shortLabel')}</p>
      <SourceCredit source={concept.source} auto={display.auto} />
    </div>
  );
}

export default OfficialStatement;
