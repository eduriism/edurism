import { useId, useState, type SubmitEvent } from 'react';
import { useNavigate } from 'react-router';
import { LanguagePicker } from '../components/LanguagePicker';
import { MathText } from '../components/MathText';
import { useContent } from '../content/ContentProvider';
import { localized } from '../content/load';
import { useI18n } from '../i18n/useT';
import { textDirection } from '../lib/dir';
import { useSession } from '../state/session';

/** Prepared languages, listed first while the search is empty. */
const PINNED = ['de', 'en', 'tr', 'es'] as const;

export function Onboarding() {
  const { t, lang: uiLang, setLang } = useI18n();
  const content = useContent();
  const session = useSession();
  const { state } = session;
  const navigate = useNavigate();
  const ids = useId();

  const [think, setThink] = useState<string | null>(state.thinkLang);
  const [cls, setCls] = useState<string>(state.classLang);
  const [entryId, setEntryId] = useState<string | null>(state.entryId);
  const [submitted, setSubmitted] = useState(false);

  if (content.status === 'loading') return <p role="status">{t('content.loading')}</p>;
  if (content.status === 'error') return <p role="alert">{t('content.error')}</p>;

  const { index } = content;
  const entries = index.content.entries;
  const thinkMissing = submitted && think === null;
  const entryMissing = submitted && entryId === null;

  function onSubmit(e: SubmitEvent<HTMLFormElement>) {
    e.preventDefault();
    setSubmitted(true);
    if (think === null || entryId === null) return;
    session.setLanguages(think, cls);
    session.chooseEntry(entryId);
    void navigate('/exercise');
  }

  return (
    <section aria-labelledby={`${ids}-title`} className="flex flex-col gap-8">
      <header className="flex flex-col gap-2">
        <h1 id={`${ids}-title`} className="text-2xl font-bold text-ink sm:text-3xl">
          {t('onboarding.title')}
        </h1>
        <p className="text-base text-ink-muted">{t('onboarding.intro')}</p>
      </header>

      <form onSubmit={onSubmit} noValidate className="flex flex-col gap-8">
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
              // Show the app in the learner's own language when we have it (falls back to English).
              setLang(code);
            }}
          />
          {thinkMissing ? (
            <p role="alert" className="text-base text-warn">
              {t('onboarding.thinkLang.missing')}
            </p>
          ) : null}
        </div>

        <LanguagePicker
          label={t('onboarding.classLang.label')}
          hint={t('onboarding.classLang.hint')}
          placeholder={t('onboarding.lang.placeholder')}
          noResultsText={t('onboarding.lang.noResults')}
          uiLang={uiLang}
          value={cls}
          pinned={PINNED}
          onChange={setCls}
        />

        <fieldset className="flex flex-col gap-3" aria-describedby={`${ids}-entry-hint`}>
          <legend className="text-lg font-semibold text-ink">{t('onboarding.entry.legend')}</legend>
          <p id={`${ids}-entry-hint`} className="-mt-1 text-sm text-ink-muted">
            {t('onboarding.entry.hint')}
          </p>
          {entries.map((entry) => {
            const concept = index.concepts.get(entry.concept);
            const name = concept ? localized(concept.name, uiLang, think ?? '', cls, 'en') : null;
            const text = localized(
              entry.text,
              think ?? '',
              uiLang,
              cls,
              entry.class_language,
              'en',
            );
            const inputId = `${ids}-entry-${entry.id}`;
            const checked = entryId === entry.id;
            return (
              <label
                key={entry.id}
                htmlFor={inputId}
                className={`flex min-h-11 cursor-pointer items-start gap-3 rounded-xl border-2 bg-surface-raised p-4 has-[:focus-visible]:outline-3 has-[:focus-visible]:outline-offset-2 has-[:focus-visible]:outline-focus ${
                  checked ? 'border-primary' : 'border-line hover:border-primary/60'
                }`}
              >
                <input
                  id={inputId}
                  type="radio"
                  name="entry"
                  value={entry.id}
                  checked={checked}
                  onChange={() => {
                    setEntryId(entry.id);
                  }}
                  className="mt-1 h-5 w-5 shrink-0 accent-primary"
                />
                <span className="flex flex-col gap-1">
                  {name ? (
                    <span
                      lang={name.lang}
                      dir={textDirection(name.lang)}
                      className="font-semibold text-ink"
                    >
                      {name.text}
                    </span>
                  ) : null}
                  {text ? (
                    <span
                      lang={text.lang}
                      dir={textDirection(text.lang)}
                      className="text-base text-ink-muted"
                    >
                      <MathText text={text.text} />
                    </span>
                  ) : null}
                </span>
              </label>
            );
          })}
          {entryMissing ? (
            <p role="alert" className="text-base text-warn">
              {t('onboarding.entry.missing')}
            </p>
          ) : null}
        </fieldset>

        <button
          type="submit"
          className="min-h-11 self-start rounded-lg bg-primary px-6 py-2 text-base font-semibold text-surface-raised hover:bg-primary-strong"
        >
          {t('onboarding.continue')}
        </button>
      </form>
    </section>
  );
}

export default Onboarding;
