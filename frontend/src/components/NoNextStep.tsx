import { useId } from 'react';
import { Link } from 'react-router';
import type { Diagnosis } from '../engine/types';
import { useT } from '../i18n/useT';
import { Sprout } from './brand/Sprout';
import { FlowPage } from './FlowPage';

/**
 * Shown by the screens after the result (repair, words, retry) when there is no diagnosis yet,
 * or when nothing could be asked ('unknown'): no next step is offered, only the way back.
 */
export function NoNextStep({ diagnosis }: { diagnosis: Diagnosis | null }) {
  const t = useT();
  const ids = useId();
  const unknown = diagnosis?.outcome === 'unknown';
  return (
    <FlowPage
      testId="no-next-step"
      labelledBy={`${ids}-lead`}
      band={
        <>
          <Sprout className="size-12" />
          <p id={`${ids}-lead`} className="text-step-1 leading-relaxed text-cloud">
            {unknown ? t('result.summary.unknown') : t('result.noDiagnosis')}
          </p>
          {unknown ? (
            <p className="text-base text-navy-tint">{t('result.summary.unknownDetail')}</p>
          ) : null}
          <Link to="/start" className="btn-lime min-h-14 self-start px-8 text-lg">
            {t('result.startLink')}
          </Link>
        </>
      }
    />
  );
}
