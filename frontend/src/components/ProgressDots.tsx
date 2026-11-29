export interface ProgressDotsProps {
  /** Number of questions already answered. */
  answered: number;
  /** Most questions the diagnosis can ask. */
  max: number;
  /** Translated text for screen readers and sighted users, e.g. "Question 3". */
  label: string;
  /** `navy` on the navy band, `light` (default) on a light page. */
  tone?: 'light' | 'navy';
}

/**
 * Progress through the diagnosis, drawn as a trail: answered nodes are filled, the current
 * one is the open ring, the rest are faint. The diagnosis may stop early, so it's a trail
 * rather than a bar that has to fill up.
 */
export function ProgressDots({ answered, max, label, tone = 'light' }: ProgressDotsProps) {
  const navy = tone === 'navy';
  const total = Math.max(max, answered + 1);
  const current = Math.min(answered + 1, total);
  return (
    <div className="flex flex-col items-start gap-2">
      <p
        aria-hidden="true"
        className={`text-sm font-medium ${navy ? 'text-navy-tint' : 'text-slate'}`}
      >
        {label}
      </p>
      <div
        className="flex items-center"
        role="progressbar"
        aria-label={label}
        aria-valuetext={label}
        aria-valuemin={0}
        aria-valuemax={total}
        aria-valuenow={current}
      >
        {Array.from({ length: total }, (_, i) => {
          const state = i < answered ? 'done' : i === answered ? 'current' : 'todo';
          return (
            <span key={i} aria-hidden="true" data-state={state} className="flex items-center">
              {i > 0 ? (
                <span
                  className={`h-0.5 w-3 transition-colors duration-200 sm:w-4 ${
                    i <= answered
                      ? navy
                        ? 'bg-cloud/70'
                        : 'bg-navy'
                      : navy
                        ? 'bg-harbor'
                        : 'bg-mist'
                  }`}
                />
              ) : null}
              <span
                className={`inline-flex items-center justify-center rounded-full transition-all duration-200 ${
                  state === 'done'
                    ? `size-2.5 ${navy ? 'bg-cloud' : 'bg-navy'}`
                    : state === 'current'
                      ? navy
                        ? 'size-4 bg-lime'
                        : 'size-3.5 border-[3px] border-navy bg-white'
                      : `size-2 ${navy ? 'bg-harbor' : 'bg-mist'}`
                }`}
              >
                {state === 'current' && navy ? (
                  <span className="size-1.5 rounded-full bg-navy" />
                ) : null}
              </span>
            </span>
          );
        })}
      </div>
    </div>
  );
}

export default ProgressDots;
