import type { Source } from '../content/types';
import { useT } from '../i18n/useT';

export interface SourceCreditProps {
  source?: Source;
  /** The text shown above is a machine translation of the English source. */
  auto?: boolean;
  className?: string;
}

/**
 * Small provenance line under a question, entry or repair step (contract 4 and 7c.5):
 * "Source: <name>, <licence>" linked to the source page, plus "adapted: <note>" and
 * "auto-translated from English" when they apply. Renders nothing without a `source`.
 * Source names are proper names and stay as they are (LTR).
 */
export function SourceCredit({ source, auto = false, className = '' }: SourceCreditProps) {
  const t = useT();
  if (!source) return null;
  const text = t('source.credit', { name: source.name, license: source.license });
  const extras = [
    ...(source.adapted && source.note ? [t('source.note', { note: source.note })] : []),
    ...(auto ? [t('source.autoFrom')] : []),
  ];
  return (
    <p className={`text-xs text-ink-muted ${className}`} data-testid="source-credit">
      {source.url ? (
        <a
          href={source.url}
          target="_blank"
          rel="noopener noreferrer"
          className="underline underline-offset-2 hover:text-primary"
        >
          {text}
        </a>
      ) : (
        text
      )}
      {extras.length > 0 ? ` · ${extras.join(' · ')}` : null}
    </p>
  );
}

export default SourceCredit;
