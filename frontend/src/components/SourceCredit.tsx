import type { Source } from '../content/types';
import { useT } from '../i18n/useT';

export interface SourceCreditProps {
  source?: Source;
  /** The text shown above is a machine translation of the English source. */
  auto?: boolean;
  className?: string;
}

/**
 * Small provenance line under a question, entry or official statement (contract 4 and 7c.5):
 * "Source: <name>, <licence>" linked to the source page, plus "adapted: <note>" and
 * "auto-translated from English" when they apply, and the source's own attribution notice.
 * Renders nothing without a `source`.
 * Source names and notes are citation records: kept as they are, in English, LTR.
 */
export function SourceCredit({ source, auto = false, className = '' }: SourceCreditProps) {
  const t = useT();
  if (!source) return null;
  return (
    <p className={`text-sm leading-relaxed text-slate ${className}`} data-testid="source-credit">
      <span>{t('source.label')} </span>
      {source.url ? (
        <a
          href={source.url}
          target="_blank"
          rel="noopener noreferrer"
          lang="en"
          dir="ltr"
          className="underline decoration-mist decoration-2 underline-offset-4 hover:text-navy hover:decoration-navy"
        >
          {source.name}
        </a>
      ) : (
        <span lang="en" dir="ltr">
          {source.name}
        </span>
      )}
      <span>, </span>
      <span dir="ltr">{source.license}</span>
      {source.adapted ? (
        <>
          <span> · {t('source.adapted')}</span>
          {source.note ? (
            <span lang="en" dir="ltr">
              : {source.note.replace(/\$/g, '')}
            </span>
          ) : null}
        </>
      ) : null}
      {auto ? <span> · {t('source.autoFrom')}</span> : null}
      {source.attribution ? (
        <span className="block" lang="en" dir="ltr" data-testid="source-attribution">
          {source.attribution}
        </span>
      ) : null}
    </p>
  );
}

export default SourceCredit;
