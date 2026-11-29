import { useEffect, useId, useRef, useState, type RefObject, type SubmitEvent } from 'react';
import { useNavigate } from 'react-router';
import { LanguagePicker } from '../components/LanguagePicker';
import { MapPicker } from '../components/MapPicker';
import { MathText } from '../components/MathText';
import { Arrow } from '../components/Arrow';
import { FlowPage } from '../components/FlowPage';
import { FlowError, FlowLoading } from '../components/FlowStates';
import { TrailLoader } from '../components/TrailLoader';
import { useContent, useGraph } from '../content/ContentProvider';
import { localized } from '../content/load';
import { covered, type GraphIndex, type Level } from '../content/graph';
import { preparedLanguages, shown } from '../content/machine';
import { graphText } from '../content/graphText';
import type { ContentIndex } from '../content/load';
import type { Entry } from '../content/types';
import { intakeEnabled, placeProblem, type Placement } from '../api/intake';
import { useI18n } from '../i18n/useT';
import { textDirection } from '../lib/dir';
import { useSession } from '../state/session';

/** Prepared languages, listed first while the search is empty. */
const PINNED = ['de', 'en', 'tr', 'es'] as const;
const LEVELS: readonly (Level | 'any')[] = ['any', 'school', 'high_school', 'university'];

type Phase =
  | { kind: 'idle' }
  | { kind: 'reading' }
  | { kind: 'placed'; placement: Placement }
  | { kind: 'unavailable' }
  | { kind: 'busy' };

/**
 * Start: the learner's two languages, then the problem they failed (or what they struggle
 * with). POST /intake places it in the concept graph (one AI step, before the diagnosis); the
 * learner confirms the concept, and the diagnosis starts there. Without the API, or if the
 * learner prefers, they pick the concept on the map themselves.
 */
export function Start() {
  const { t, lang: uiLang, setLang } = useI18n();
  const graph = useGraph();
  const content = useContent();
  const session = useSession();
  const { state } = session;
  const navigate = useNavigate();
  const ids = useId();

  const [problem, setProblemText] = useState(state.problemText ?? '');
  const [answer, setAnswer] = useState('');
  const [level, setLevel] = useState<Level | 'any'>('any');
  const [think, setThink] = useState<string | null>(state.thinkLang);
  const [cls, setCls] = useState<string | null>(state.classLang);
  const [submitted, setSubmitted] = useState(false);
  const [phase, setPhase] = useState<Phase>({ kind: 'idle' });
  const [starting, setStarting] = useState<string | null>(null);
  const [startFailed, setStartFailed] = useState(false);
  const resultRef = useRef<HTMLHeadingElement>(null);

  useEffect(() => {
    if (phase.kind !== 'idle' && phase.kind !== 'reading') resultRef.current?.focus();
  }, [phase]);

  if (graph.status === 'loading' || (graph.status === 'none' && content.status === 'loading'))
    return <FlowLoading stage={1} text={t('content.loading')} />;
  if (graph.status === 'error' || (graph.status === 'none' && content.status === 'error'))
    return <FlowError stage={1} message={t('content.error')} />;

  const g = graph.status === 'ready' ? graph.index : null;
  const pack = content.status === 'ready' ? content.index : null;
  const classCodes = g ? g.graph.languages : pack ? preparedLanguages(pack.content) : [];
  const clsValue = cls !== null && classCodes.includes(cls) ? cls : null;
  const titleLangs = [uiLang, think, cls];
  const problemMissing = submitted && problem.trim() === '' && phase.kind === 'idle';

  function languagesReady(): boolean {
    setSubmitted(true);
    if (think === null || clsValue === null) return false;
    session.setLanguages(think, clsValue);
    return true;
  }

  async function begin(concept: string, suspects: readonly string[] = []) {
    if (!languagesReady()) return;
    const text = problem.trim();
    session.setProblem(text === '' ? null : text);
    setStarting(concept);
    setStartFailed(false);
    let ok = false;
    try {
      ok = await session.chooseStart({ concept, suspects: [...suspects] });
    } catch {
      ok = false; // network or a bad bank file: say so, never leave the buttons disabled
    }
    setStarting(null);
    if (ok) void navigate('/exercise');
    else setStartFailed(true);
  }

  function beginEntry(entryId: string) {
    if (!languagesReady()) return;
    const text = problem.trim();
    session.setProblem(text === '' ? null : text);
    session.chooseEntry(entryId);
    void navigate('/exercise');
  }

  async function onSubmit(e: SubmitEvent<HTMLFormElement>) {
    e.preventDefault();
    setSubmitted(true);
    if (problem.trim() === '' || think === null || clsValue === null) return;
    if (!intakeEnabled()) {
      setPhase({ kind: 'unavailable' });
      return;
    }
    setPhase({ kind: 'reading' });
    const res = await placeProblem({
      text: problem.trim(),
      answer,
      ...(level !== 'any' ? { level } : {}),
    });
    if (res.kind === 'placed') setPhase({ kind: 'placed', placement: res.placement });
    else setPhase({ kind: res.kind });
  }

  const conceptLabel = (cid: string) => {
    const c = g?.concepts.get(cid);
    return c ? graphText(c.name, c.translation_status, titleLangs) : null;
  };

  return (
    <FlowPage
      stage={1}
      titleId={`${ids}-title`}
      title={t('start.title')}
      lead={t(g ? 'start.intro.open' : 'start.intro')}
    >
      <form
        onSubmit={(e) => {
          void onSubmit(e);
        }}
        noValidate
        aria-labelledby={`${ids}-title`}
        className="flex flex-col gap-6"
      >
        <div className="card flex flex-col gap-5">
          <SectionHeading n={1} text={t('start.section.languages')} />
          <div className="grid gap-5 sm:grid-cols-2">
            <div className="flex flex-col gap-1">
              <LanguagePicker
                label={t('onboarding.thinkLang.label')}
                hint={t('onboarding.thinkLang.hint')}
                placeholder={t('onboarding.lang.placeholder')}
                noResultsText={t('onboarding.lang.noResults')}
                uiLang={uiLang}
                value={think}
                pinned={PINNED}
                onChange={(code) => {
                  setThink(code);
                  setLang(code);
                }}
              />
              {submitted && think === null ? (
                <p role="alert" className="text-base text-coral-ink">
                  {t('onboarding.thinkLang.missing')}
                </p>
              ) : null}
            </div>

            <div className="flex flex-col gap-1">
              <LanguagePicker
                label={t('onboarding.classLang.label')}
                hint={t('onboarding.classLang.hint')}
                placeholder={t('onboarding.lang.placeholder')}
                noResultsText={t('onboarding.lang.noResults')}
                uiLang={uiLang}
                value={clsValue}
                pinned={PINNED}
                codes={classCodes}
                onChange={setCls}
              />
              {submitted && clsValue === null ? (
                <p role="alert" className="text-base text-coral-ink">
                  {t('onboarding.classLang.missing')}
                </p>
              ) : null}
            </div>
          </div>
        </div>

        {g ? (
          <div className="card flex flex-col gap-6">
            <SectionHeading n={2} text={t('start.section.exercise')} />
            <div className="flex flex-col gap-2">
              <label htmlFor={`${ids}-problem`} className="text-lg font-semibold text-navy">
                {t('start.open.label')}
              </label>
              <p id={`${ids}-problem-hint`} className="text-base text-slate">
                {t('start.open.hint')}
              </p>
              <textarea
                id={`${ids}-problem`}
                rows={4}
                value={problem}
                dir="auto"
                maxLength={2000}
                placeholder={t('start.open.placeholder')}
                aria-invalid={problemMissing}
                aria-describedby={`${ids}-problem-hint${problemMissing ? ` ${ids}-problem-error` : ''}`}
                onChange={(e) => {
                  setProblemText(e.target.value);
                  if (phase.kind !== 'reading') setPhase({ kind: 'idle' });
                }}
                className="field mt-1 min-h-32 resize-y bg-cloud text-lg leading-relaxed focus:bg-white"
              />
              {problemMissing ? (
                <p id={`${ids}-problem-error`} role="alert" className="text-base text-coral-ink">
                  {t('start.open.missing')}
                </p>
              ) : null}
              <Examples
                index={g}
                langs={titleLangs}
                level={level}
                onPick={(text) => {
                  setProblemText(text);
                  setPhase({ kind: 'idle' });
                }}
              />
            </div>

            <div className="grid gap-5 sm:grid-cols-[1fr_auto] sm:items-start">
              <div className="flex flex-col gap-2">
                <label htmlFor={`${ids}-answer`} className="text-base font-semibold text-navy">
                  {t('start.open.answer')}
                </label>
                <input
                  id={`${ids}-answer`}
                  type="text"
                  dir="auto"
                  maxLength={200}
                  value={answer}
                  onChange={(e) => {
                    setAnswer(e.target.value);
                  }}
                  className="field"
                />
              </div>

              <fieldset className="min-w-0">
                <legend className="mb-2 text-base font-semibold text-navy">
                  {t('start.level.label')}
                </legend>
                <div className="flex flex-wrap gap-1 rounded-3xl bg-cloud p-1 sm:rounded-full">
                  {LEVELS.map((lv) => (
                    <label
                      key={lv}
                      className="flex min-h-11 cursor-pointer items-center rounded-full px-4 text-base text-navy transition-colors hover:bg-mist has-checked:bg-navy has-checked:text-cloud has-focus-visible:outline-3 has-focus-visible:outline-offset-2 has-focus-visible:outline-harbor has-focus-visible:outline-solid"
                    >
                      <input
                        type="radio"
                        name={`${ids}-level`}
                        value={lv}
                        checked={level === lv}
                        onChange={() => {
                          setLevel(lv);
                        }}
                        className="sr-only"
                      />
                      <span>{t(`start.level.${lv}`)}</span>
                    </label>
                  ))}
                </div>
              </fieldset>
            </div>

            <div className="flex flex-col items-stretch gap-3 sm:items-start">
              <button
                type="submit"
                className="btn-primary min-h-14 w-full px-8 text-lg sm:w-auto"
                disabled={phase.kind === 'reading'}
              >
                {phase.kind === 'reading' ? t('start.open.reading') : t('start.open.submit')}
                <Arrow />
              </button>
              <p className="text-sm text-slate">{t('start.open.privacy')}</p>
            </div>
            {phase.kind === 'reading' ? <TrailLoader text={t('start.open.reading')} /> : null}
          </div>
        ) : null}
      </form>

      {g && phase.kind === 'placed' ? (
        <PlacementCard
          ids={ids}
          index={g}
          placement={phase.placement}
          headingRef={resultRef}
          label={conceptLabel}
          starting={starting}
          onStart={(cid, suspects) => {
            void begin(cid, suspects);
          }}
        />
      ) : null}

      {phase.kind === 'unavailable' || phase.kind === 'busy' ? (
        <section
          aria-labelledby={`${ids}-result`}
          className="card step-enter flex flex-col gap-2 border-s-4 border-coral"
        >
          <h2
            id={`${ids}-result`}
            ref={resultRef}
            tabIndex={-1}
            className="text-step-1 font-semibold text-navy"
          >
            {t(phase.kind === 'busy' ? 'start.open.busy' : 'start.open.unavailable')}
          </h2>
          <p className="text-base text-navy">{t('start.open.useMap')}</p>
        </section>
      ) : null}

      {startFailed ? (
        <p role="alert" className="text-base text-coral-ink">
          {t('start.open.startFailed')}
        </p>
      ) : null}

      {g ? (
        <MapPicker
          index={g}
          langs={titleLangs}
          open={phase.kind === 'unavailable' || phase.kind === 'busy'}
          starting={starting}
          onPick={(cid) => {
            void begin(cid);
          }}
        />
      ) : pack ? (
        <EntryList
          index={pack}
          langs={titleLangs}
          onPick={(id) => {
            beginEntry(id);
          }}
        />
      ) : null}
    </FlowPage>
  );
}

/** Numbered section heading of a Start card. The number is decoration. */
function SectionHeading({ n, text }: { n: number; text: string }) {
  return (
    <h2 className="flex items-baseline gap-2 text-step-1 font-semibold text-navy">
      <span aria-hidden="true" className="text-slate tabular-nums">
        {n} ·
      </span>
      {text}
    </h2>
  );
}

function Examples({
  index,
  langs,
  level,
  onPick,
}: {
  index: GraphIndex;
  langs: readonly (string | null)[];
  level: Level | 'any';
  onPick: (text: string) => void;
}) {
  const { t } = useI18n();
  const examples = index.graph.examples.filter((ex) => level === 'any' || ex.level === level);
  if (examples.length === 0) return null;
  return (
    <div className="flex flex-col gap-2">
      <p className="text-sm font-medium text-slate">{t('start.examples')}</p>
      <ul className="flex flex-wrap gap-2">
        {examples.map((ex) => {
          const shownText = graphText(ex.text, ex.translation_status, langs);
          if (!shownText) return null;
          return (
            <li key={ex.id}>
              <button
                type="button"
                data-example={ex.id}
                className="min-h-11 rounded-full bg-cloud px-4 py-2 text-start text-sm text-navy ring-1 ring-mist transition-shadow hover:ring-navy"
                onClick={() => {
                  onPick(shownText.text);
                }}
              >
                <span lang={shownText.lang} dir={textDirection(shownText.lang)}>
                  <MathText text={shownText.text} />
                </span>
              </button>
            </li>
          );
        })}
      </ul>
    </div>
  );
}

function PlacementCard({
  ids,
  index,
  placement,
  headingRef,
  label,
  starting,
  onStart,
}: {
  ids: string;
  index: GraphIndex;
  placement: Placement;
  headingRef: RefObject<HTMLHeadingElement | null>;
  label: (cid: string) => { text: string; lang: string; auto: boolean } | null;
  starting: string | null;
  onStart: (cid: string, suspects: readonly string[]) => void;
}) {
  const { t } = useI18n();
  const cid = placement.concept_id;
  const concept = cid ? index.concepts.get(cid) : undefined;
  const name = cid ? label(cid) : null;
  const area = concept ? index.areas.get(concept.area) : undefined;
  const areaTitle = area ? graphText(area.title, area.translation_status, [null]) : null;
  const alternatives = placement.alternatives.filter(
    (a) => index.concepts.has(a) && covered(index, a),
  );
  const suspects = placement.suspects.filter((s) => index.concepts.has(s));
  const okConcept =
    placement.status === 'ok' && concept !== undefined && covered(index, concept.id)
      ? concept
      : null;
  const ok = okConcept !== null;

  let title: string;
  if (placement.status === 'not_math') title = t('start.placed.notMath');
  else if (placement.status === 'too_vague' || !concept) title = t('start.placed.tooVague');
  else if (ok) title = t('start.placed.title', { concept: name?.text ?? concept.id });
  else title = t('start.placed.notCovered', { concept: name?.text ?? concept.id });

  return (
    <section
      aria-labelledby={`${ids}-result`}
      className={`step-enter flex flex-col gap-4 ${
        ok
          ? 'on-navy rounded-3xl bg-navy p-6 text-cloud sm:p-8'
          : 'card border-s-4 border-coral text-navy'
      }`}
      data-testid="placement"
    >
      <h2
        id={`${ids}-result`}
        ref={headingRef}
        tabIndex={-1}
        className={`flex items-start gap-3 text-step-1 font-semibold ${ok ? 'text-cloud' : 'text-navy'}`}
      >
        {ok ? (
          <span aria-hidden="true" className="found-node node-pop mt-1 size-6 ring-2 ring-lime" />
        ) : null}
        <span>{title}</span>
      </h2>
      {concept && areaTitle ? (
        <p className={`-mt-2 text-sm ${ok ? 'text-navy-tint' : 'text-slate'}`}>
          {t(`start.level.${concept.level}`)} · {areaTitle.text}
          {name?.auto ? ` · ${t('translation.auto')}` : ''}
        </p>
      ) : null}
      {placement.status === 'too_vague' ? (
        <p className="text-base text-navy">{t('start.placed.tooVagueHint')}</p>
      ) : null}
      {!ok && concept && placement.status !== 'not_math' && placement.status !== 'too_vague' ? (
        <p className="text-base text-navy">{t('start.placed.notCoveredHint')}</p>
      ) : null}
      {okConcept ? (
        <>
          <p className="text-base text-cloud">{t('start.placed.question')}</p>
          <button
            type="button"
            className="btn-lime min-h-14 self-start px-8 text-lg"
            disabled={starting !== null}
            onClick={() => {
              onStart(okConcept.id, suspects);
            }}
          >
            {starting === okConcept.id ? t('common.loading') : t('start.placed.yes')}
          </button>
        </>
      ) : null}
      {alternatives.length > 0 ? (
        <div className="flex flex-col gap-2">
          <p className={`text-sm font-medium ${ok ? 'text-navy-tint' : 'text-slate'}`}>
            {t('start.placed.also')}
          </p>
          <ul className="flex flex-wrap gap-2">
            {alternatives.map((a) => {
              const alt = label(a);
              return (
                <li key={a}>
                  <button
                    type="button"
                    className={ok ? 'btn-on-navy' : 'btn-secondary'}
                    disabled={starting !== null}
                    onClick={() => {
                      onStart(a, []);
                    }}
                  >
                    <span lang={alt?.lang} dir={alt ? textDirection(alt.lang) : undefined}>
                      <MathText text={alt?.text ?? a} />
                    </span>
                  </button>
                </li>
              );
            })}
          </ul>
        </div>
      ) : null}
      <p className={`text-sm ${ok ? 'text-navy-tint' : 'text-slate'}`}>{t('start.placed.orMap')}</p>
    </section>
  );
}

/** Static v2 pack: its fixed entry exercises (no graph, no intake). */
function EntryList({
  index,
  langs,
  onPick,
}: {
  index: ContentIndex;
  langs: readonly (string | null)[];
  onPick: (entryId: string) => void;
}) {
  const { t } = useI18n();
  const ids = useId();
  const title = (entry: Entry) => {
    const topic = index.content.topics?.find((tp) => tp.entry_id === entry.id);
    const hit = topic ? shown(index.content, topic.title, topic.translation_status, langs) : null;
    if (hit) return hit;
    const concept = index.concepts.get(entry.concept);
    return concept ? shown(index.content, concept.name, concept.translation_status, langs) : null;
  };
  return (
    <section aria-labelledby={`${ids}-topics`} className="card flex flex-col gap-4">
      <h2 id={`${ids}-topics`} className="text-step-1 font-semibold text-navy">
        {t('start.topics.title')}
      </h2>
      <ul className="flex flex-col gap-3" data-testid="covered-topics">
        {index.content.entries.map((entry) => {
          const tt = title(entry);
          return (
            <li key={entry.id}>
              <button
                type="button"
                data-topic={entry.id}
                className="flex w-full items-center justify-between gap-3 rounded-2xl bg-cloud px-5 py-4 text-start transition-colors hover:bg-lime-wash/60"
                onClick={() => {
                  onPick(entry.id);
                }}
              >
                <span className="flex flex-col items-start gap-1">
                  <span lang={tt?.lang} className="font-semibold text-navy">
                    {tt?.text ?? localized(entry.text, 'en')?.text ?? entry.id}
                  </span>
                  {tt?.auto ? (
                    <span className="text-sm text-slate">{t('translation.auto')}</span>
                  ) : null}
                </span>
                <Arrow className="text-navy" />
              </button>
            </li>
          );
        })}
      </ul>
    </section>
  );
}

export default Start;
