import type { MessageKey } from '../i18n/translate';
import { useT } from '../i18n/useT';

export type JourneyStage = 1 | 2 | 3;

// The landing page's three promises double as the journey's stage names.
const STAGES: readonly MessageKey[] = [
  'landing.how.1.title',
  'landing.how.2.title',
  'landing.how.3.title',
];

/**
 * Where the learner is on the journey: three stages drawn as a trail on the navy band.
 * Orientation only, no time or score.
 */
export function JourneyTrail({ stage }: { stage: JourneyStage }) {
  const t = useT();
  return (
    <nav aria-label={t('journey.label')} className="mb-6 sm:mb-8">
      <ol className="flex flex-wrap items-center gap-2">
        {STAGES.map((key, i) => {
          const n = i + 1;
          const state = n < stage ? 'done' : n === stage ? 'current' : 'todo';
          return (
            <li
              key={key}
              data-state={state}
              aria-current={state === 'current' ? 'step' : undefined}
              className="flex items-center gap-2"
            >
              {i > 0 ? (
                <span
                  aria-hidden="true"
                  className={`h-0.5 w-6 rounded-full sm:w-10 ${n <= stage ? 'bg-cloud/70' : 'bg-harbor'}`}
                />
              ) : null}
              <span aria-hidden="true" className="flex size-4 items-center justify-center">
                {state === 'done' ? (
                  <span className="size-2.5 rounded-full bg-cloud" />
                ) : state === 'current' ? (
                  <span className="flex size-4 items-center justify-center rounded-full bg-lime">
                    <span className="size-1.5 rounded-full bg-navy" />
                  </span>
                ) : (
                  <span className="size-2 rounded-full bg-harbor" />
                )}
              </span>
              <span
                className={
                  state === 'current'
                    ? 'text-sm font-medium text-cloud'
                    : 'sr-only text-sm text-navy-tint sm:not-sr-only'
                }
              >
                {t(key)}
              </span>
            </li>
          );
        })}
      </ol>
    </nav>
  );
}

export default JourneyTrail;
