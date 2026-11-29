import { Link } from 'react-router';
import type { Source } from '../content/types';
import { useT } from '../i18n/useT';

export interface SourceCreditProps {
  source?: Source;
  /** The text shown above is a machine translation of the English source. */
  auto?: boolean;
  className?: string;
}

/**
 * Small, collapsed provenance note under a question, entry or official statement: one quiet
 * "Source" disclosure (name, licence, link, changes, attribution) and "auto-translated" when it
 * applies. Full credits for every source are on /credits. Renders nothing without a `source`.
 * Source names and notes are citation records: kept as they are, in English, LTR.
 */
export function SourceCredit({ source, auto = false, className = '' }: SourceCreditProps) {
  const t = useT();
  if (!source) return null;
  return (
    <div className={`text-xs leading-relaxed text-slate ${className}`} data-testid="source-credit">
      {auto ? <span className="me-3">{t('source.autoFrom')}</span> : null}
      <details className="inline" data-source-details="">
        <summary className="inline cursor-pointer underline decoration-mist decoration-2 underline-offset-4 hover:text-navy">
          {t('source.label')}
        </summary>
        <span className="mt-1 block">
          {source.url ? (
            <a
              href={source.url}
              target="_blank"
              rel="noopener noreferrer"
              lang="en"
              dir="ltr"
              className="underline underline-offset-4 hover:text-navy"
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
          {source.attribution ? (
            <span className="block" lang="en" dir="ltr" data-testid="source-attribution">
              {source.attribution}
            </span>
          ) : null}
          <Link to="/credits" className="block underline underline-offset-4 hover:text-navy">
            {t('footer.credits')}
          </Link>
        </span>
      </details>
    </div>
  );
}

export default SourceCredit;
