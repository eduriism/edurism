export interface ProgressDotsProps {
  /** Number of questions already answered. */
  answered: number;
  /** Most questions the diagnosis can ask. */
  max: number;
  /** Translated text for screen readers and sighted users, e.g. "Question 3". */
  label: string;
}

/** Progress through the diagnosis: filled dots are answered, the ringed dot is the current question. */
export function ProgressDots({ answered, max, label }: ProgressDotsProps) {
  const total = Math.max(max, answered + 1);
  const current = Math.min(answered + 1, total);
  return (
    <div className="flex flex-col items-start gap-2">
      <p aria-hidden="true" className="text-sm font-medium text-ink/80">
        {label}
      </p>
      <div
        className="flex flex-wrap items-center gap-1.5"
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
            <span
              key={i}
              aria-hidden="true"
              data-state={state}
              className={`inline-block h-2.5 w-2.5 rounded-full ${
                state === 'done'
                  ? 'bg-primary'
                  : state === 'current'
                    ? 'bg-surface ring-2 ring-primary ring-offset-1'
                    : 'bg-ink/20'
              }`}
            />
          );
        })}
      </div>
    </div>
  );
}

export default ProgressDots;
