// Small pictures for "How it works" on the landing page. Each one is a simplified piece of the
// screen the learner really sees at that step (start screen, question screen, result map), so
// the pictures promise nothing the app doesn't show. Decorative: the step text says it all.
import { useI18n } from '../../i18n/useT';
import { languageName } from '../../pages/flow';

const FRAME = 'relative h-52 overflow-hidden rounded-3xl p-5';

/** Step 1: the start screen. A described problem and the two language choices. */
export function DescribePicture() {
  return (
    <div
      aria-hidden="true"
      className={`${FRAME} flex flex-col gap-4 border-2 border-mist bg-white`}
    >
      <div className="flex flex-1 flex-col gap-2.5 rounded-xl border-2 border-mist p-3.5">
        <span className="h-2 w-[88%] rounded-full bg-mist" />
        <span className="h-2 w-[72%] rounded-full bg-mist" />
        <span className="h-2 w-[54%] rounded-full bg-mist" />
        <span className="mt-auto inline-block h-4 w-0.5 bg-navy" />
      </div>
      <div className="flex flex-wrap gap-2 text-sm font-medium">
        <span className="rounded-full bg-navy px-3 py-1 text-cloud">
          {languageName('tr', 'tr')}
        </span>
        <span className="rounded-full border-2 border-navy/80 px-3 py-0.5 text-navy">
          {languageName('de', 'de')}
        </span>
      </div>
    </div>
  );
}

/** Step 2: a question screen. Progress trail, the same question in the learner's language, an answer. */
export function AnswerPicture() {
  const { t, lang } = useI18n();
  const trail = ['done', 'done', 'done', 'current', 'todo', 'todo', 'todo'] as const;
  return (
    <div
      aria-hidden="true"
      className={`${FRAME} flex flex-col gap-4 border-2 border-mist bg-white`}
    >
      <div className="flex items-center">
        {trail.map((s, i) => (
          <span key={i} className="flex items-center">
            {i > 0 ? (
              <span className={`h-0.5 w-4 ${s === 'todo' ? 'bg-mist' : 'bg-navy'}`} />
            ) : null}
            <span
              className={`inline-block rounded-full ${
                s === 'done'
                  ? 'size-2.5 bg-navy'
                  : s === 'current'
                    ? 'size-3.5 border-[3px] border-navy bg-white'
                    : 'size-2 bg-mist'
              }`}
            />
          </span>
        ))}
      </div>
      <span className="self-start rounded-full bg-coral/15 px-3 py-1 text-sm font-medium text-coral-ink">
        {t('diagnosis.sameInYours', { language: languageName('tr', lang) })}
      </span>
      <div className="flex flex-col gap-2">
        <span className="h-2.5 w-[80%] rounded-full bg-navy/25" />
        <span className="h-2.5 w-[55%] rounded-full bg-navy/25" />
      </div>
      <div className="mt-auto flex items-center gap-2">
        <span className="flex h-11 w-28 items-center rounded-xl border-2 border-navy bg-white px-3 text-lg text-navy tabular-nums">
          24
        </span>
        <span className="flex h-11 items-center rounded-full bg-navy px-5 text-sm font-medium text-cloud">
          {t('diagnosis.submit')}
        </span>
      </div>
    </div>
  );
}

/** Step 3: the result map. The trail ends at the found node: the idea to learn first. */
export function LearnPicture() {
  const { t } = useI18n();
  return (
    <div aria-hidden="true" className={`${FRAME} bg-navy`}>
      <svg viewBox="0 0 300 150" className="h-full w-full overflow-visible">
        <line
          x1="40"
          y1="22"
          x2="110"
          y2="62"
          className="stroke-cloud"
          strokeWidth="3"
          strokeLinecap="round"
        />
        <line
          x1="110"
          y1="62"
          x2="70"
          y2="118"
          className="stroke-cloud"
          strokeWidth="3"
          strokeLinecap="round"
        />
        <line
          x1="110"
          y1="62"
          x2="190"
          y2="40"
          className="stroke-cloud"
          strokeWidth="2"
          strokeLinecap="round"
          opacity=".25"
        />
        <line
          x1="40"
          y1="22"
          x2="20"
          y2="70"
          className="stroke-cloud"
          strokeWidth="2"
          strokeLinecap="round"
          opacity=".25"
        />
        <circle cx="20" cy="70" r="5" className="fill-cloud" opacity=".35" />
        <circle cx="190" cy="40" r="5" className="fill-cloud" opacity=".35" />
        <circle cx="40" cy="22" r="8" className="fill-navy stroke-cloud" strokeWidth="3.5" />
        <circle cx="110" cy="62" r="7" className="fill-cloud" />
        <circle cx="70" cy="118" r="22" className="fill-lime" opacity=".2" />
        <circle cx="70" cy="118" r="13" className="fill-lime" />
        <circle cx="70" cy="118" r="5.5" className="fill-navy" />
        <text x="96" y="108" className="fill-cloud" fontSize="19" fontWeight="600">
          {t('landing.map.fractions')}
        </text>
        <rect x="96" y="120" width="96" height="28" rx="14" className="fill-lime" />
        <text
          x="144"
          y="139"
          textAnchor="middle"
          className="fill-navy"
          fontSize="13"
          fontWeight="600"
        >
          {t('landing.map.found')}
        </text>
      </svg>
    </div>
  );
}
