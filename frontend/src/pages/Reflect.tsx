import { useId, useState, type SubmitEvent } from 'react';
import { Navigate, useNavigate } from 'react-router';
import { Arrow } from '../components/Arrow';
import { FlowPage } from '../components/FlowPage';
import { FlowError, FlowLoading } from '../components/FlowStates';
import { useContent } from '../content/ContentProvider';
import type { ContentIndex } from '../content/load';
import { shown } from '../content/machine';
import type { Concept } from '../content/types';
import { useI18n } from '../i18n/useT';
import { textDirection } from '../lib/dir';
import { useSession } from '../state/session';

/** Matches SessionState.reflection's documented value. */
const NOT_SURE = 'not_sure';
/** How many prerequisite steps below the entry concept we offer, to keep the list short. */
const MAX_DEPTH = 2;

/** Entry concept plus its prerequisites up to `MAX_DEPTH` steps down, nearest first. */
function reflectionOptions(index: ContentIndex, entryConcept: string): Concept[] {
  const depth = new Map<string, number>([[entryConcept, 0]]);
  const queue = [entryConcept];
  while (queue.length > 0) {
    const id = queue.shift() ?? '';
    const d = depth.get(id) ?? 0;
    if (d >= MAX_DEPTH) continue;
    for (const p of index.concepts.get(id)?.prereqs ?? []) {
      if (!depth.has(p)) {
        depth.set(p, d + 1);
        queue.push(p);
      }
    }
  }
  return [...depth.keys()]
    .map((id) => index.concepts.get(id))
    .filter((c): c is Concept => c !== undefined)
    .sort((a, b) => b.layer - a.layer);
}

export function Reflect() {
  const { t, lang: uiLang } = useI18n();
  const content = useContent();
  const session = useSession();
  const { state } = session;
  const navigate = useNavigate();
  const ids = useId();
  const [choice, setChoice] = useState<string | null>(state.reflection);
  const [submitted, setSubmitted] = useState(false);

  if (content.status === 'loading') return <FlowLoading stage={2} text={t('content.loading')} />;
  if (content.status === 'error') return <FlowError stage={2} message={t('content.error')} />;

  const entry = state.entryId ? content.index.entries.get(state.entryId) : undefined;
  if (!entry) return <Navigate to="/start" replace />;

  const thinkLang = state.thinkLang ?? state.classLang;
  const concepts = reflectionOptions(content.index, entry.concept);
  const options = [
    ...concepts.map((c) => ({
      value: c.id,
      label: shown(content.index.content, c.name, c.translation_status, [
        thinkLang,
        uiLang,
        state.classLang,
      ]) ?? { text: c.id, lang: 'en', auto: false },
    })),
    { value: NOT_SURE, label: { text: t('reflect.notSure'), lang: uiLang, auto: false } },
  ];

  function onSubmit(e: SubmitEvent<HTMLFormElement>) {
    e.preventDefault();
    setSubmitted(true);
    if (choice === null) return;
    session.setReflection(choice);
    void navigate('/result');
  }

  const renderOption = (opt: (typeof options)[number]) => {
    const inputId = `${ids}-${opt.value}`;
    const checked = choice === opt.value;
    const notSure = opt.value === NOT_SURE;
    return (
      <label
        key={opt.value}
        htmlFor={inputId}
        className="flex min-h-16 cursor-pointer items-center gap-4 rounded-2xl bg-cloud px-5 py-3 transition-colors hover:bg-mist/60 has-checked:bg-lime-wash has-checked:ring-2 has-checked:ring-navy has-focus-visible:outline-3 has-focus-visible:outline-offset-3 has-focus-visible:outline-harbor has-focus-visible:outline-solid"
      >
        <input
          id={inputId}
          type="radio"
          name="reflection"
          value={opt.value}
          checked={checked}
          onChange={() => {
            setChoice(opt.value);
          }}
          className="sr-only"
        />
        <span
          aria-hidden="true"
          className={
            checked
              ? 'found-node size-5'
              : `size-5 shrink-0 rounded-full border-2 border-slate ${notSure ? 'border-dashed' : ''}`
          }
        />
        <span
          lang={opt.label.lang}
          dir={textDirection(opt.label.lang)}
          className="text-lg text-navy"
        >
          {opt.label.text}
          {opt.label.auto ? (
            <span lang={uiLang} className="ms-2 text-sm text-slate">
              ({t('translation.auto')})
            </span>
          ) : null}
        </span>
      </label>
    );
  };

  return (
    <FlowPage
      stage={2}
      titleId={`${ids}-title`}
      title={t('reflect.title')}
      lead={t('reflect.intro')}
      leadId={`${ids}-intro`}
    >
      <form onSubmit={onSubmit} noValidate className="flex flex-col gap-6">
        <fieldset
          aria-labelledby={`${ids}-title`}
          aria-describedby={`${ids}-intro`}
          className="card flex flex-col gap-3"
        >
          {options.filter((o) => o.value !== NOT_SURE).map(renderOption)}
          <div className="mt-2 border-t border-mist pt-4">
            {options.filter((o) => o.value === NOT_SURE).map(renderOption)}
          </div>
          {submitted && choice === null ? (
            <p role="alert" className="text-base text-coral-ink">
              {t('reflect.missing')}
            </p>
          ) : null}
        </fieldset>

        <button type="submit" className="btn-primary min-h-14 self-start px-8 text-lg">
          {t('reflect.continue')}
          <Arrow />
        </button>
      </form>
    </FlowPage>
  );
}

export default Reflect;
