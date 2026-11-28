import { Link } from 'react-router';
import type { Diagnosis } from '../engine/types';
import { useT } from '../i18n/useT';

/**
 * Shown by the screens after the result (repair, words, retry) when there is no diagnosis yet,
 * or when nothing could be asked ('unknown'): no next step is offered, only the way back.
 */
export function NoNextStep({ diagnosis }: { diagnosis: Diagnosis | null }) {
  const t = useT();
  const unknown = diagnosis?.outcome === 'unknown';
  return (
    <section className="flow" data-testid="no-next-step">
      <p className="lead">{unknown ? t('result.summary.unknown') : t('result.noDiagnosis')}</p>
      {unknown ? <p className="text-base text-slate">{t('result.summary.unknownDetail')}</p> : null}
      <Link to="/start" className="btn-primary self-start">
        {t('result.startLink')}
      </Link>
    </section>
  );
}
