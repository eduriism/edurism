import { useId, useState, type SubmitEvent } from 'react';
import { Navigate, useNavigate } from 'react-router';
import { useContent } from '../content/ContentProvider';
import type { ContentIndex } from '../content/load';
import { localized } from '../content/load';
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

  if (content.status === 'loading') return <p role="status">{t('content.loading')}</p>;
  if (content.status === 'error') return <p role="alert">{t('content.error')}</p>;

  const entry = state.entryId ? content.index.entries.get(state.entryId) : undefined;
  if (!entry) return <Navigate to="/" replace />;

  const thinkLang = state.thinkLang ?? state.classLang;
  const concepts = reflectionOptions(content.index, entry.concept);
  const options = [
    ...concepts.map((c) => ({
      value: c.id,
      label: localized(c.name, thinkLang, uiLang, state.classLang, 'en') ?? {
        text: c.id,
        lang: 'en',
      },
    })),
    { value: NOT_SURE, label: { text: t('reflect.notSure'), lang: uiLang } },
  ];

  function onSubmit(e: SubmitEvent<HTMLFormElement>) {
    e.preventDefault();
    setSubmitted(true);
    if (choice === null) return;
    session.setReflection(choice);
    void navigate('/result');
  }

  return (
    <section aria-labelledby={`${ids}-title`} className="flex flex-col gap-6">
      <form onSubmit={onSubmit} noValidate className="flex flex-col gap-6">
        <fieldset className="flex flex-col gap-3" aria-describedby={`${ids}-intro`}>
          <legend id={`${ids}-title`} className="mb-2 text-2xl font-bold text-ink sm:text-3xl">
            <h1>{t('reflect.title')}</h1>
          </legend>
          <p id={`${ids}-intro`} className="text-base text-ink-muted">
            {t('reflect.intro')}
          </p>
          {options.map((opt) => {
            const inputId = `${ids}-${opt.value}`;
            const checked = choice === opt.value;
            return (
              <label
                key={opt.value}
                htmlFor={inputId}
                className={`flex min-h-11 cursor-pointer items-center gap-3 rounded-xl border-2 bg-surface-raised px-4 py-3 has-[:focus-visible]:outline-3 has-[:focus-visible]:outline-offset-2 has-[:focus-visible]:outline-focus ${
                  checked ? 'border-primary' : 'border-line hover:border-primary/60'
                }`}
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
                  className="h-5 w-5 shrink-0 accent-primary"
                />
                <span
                  lang={opt.label.lang}
                  dir={textDirection(opt.label.lang)}
                  className="text-base text-ink"
                >
                  {opt.label.text}
                </span>
              </label>
            );
          })}
          {submitted && choice === null ? (
            <p role="alert" className="text-base text-warn">
              {t('reflect.missing')}
            </p>
          ) : null}
        </fieldset>

        <button
          type="submit"
          className="min-h-11 self-start rounded-lg bg-primary px-6 py-2 text-base font-semibold text-surface-raised hover:bg-primary-strong"
        >
          {t('reflect.continue')}
        </button>
      </form>
    </section>
  );
}

export default Reflect;
