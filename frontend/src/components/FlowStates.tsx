import type { ReactNode } from 'react';
import { useT } from '../i18n/useT';
import { FlowPage } from './FlowPage';
import type { JourneyStage } from './JourneyTrail';
import { TrailLoader } from './TrailLoader';

/** Loading state of a flow page: the navy band with the trail loader. */
export function FlowLoading({ stage, text }: { stage?: JourneyStage; text?: string }) {
  const t = useT();
  return (
    <FlowPage
      stage={stage}
      compact
      band={<TrailLoader tone="navy" text={text ?? t('common.loading')} />}
    />
  );
}

/**
 * Error state of a flow page: one coral-edged card with the message and one way on.
 * The default action is a full page load of the start screen, so content is fetched again.
 */
export function FlowError({
  stage,
  message,
  action,
}: {
  stage?: JourneyStage;
  message: string;
  action?: ReactNode;
}) {
  const t = useT();
  return (
    <FlowPage stage={stage} compact band={<span aria-hidden="true" className="block h-2" />}>
      <div className="card flex flex-col items-start gap-5 border-s-4 border-coral">
        <p role="alert" className="text-step-1 text-navy">
          {message}
        </p>
        {action ?? (
          <a href="/start" className="btn-primary">
            {t('result.startLink')}
          </a>
        )}
      </div>
    </FlowPage>
  );
}
