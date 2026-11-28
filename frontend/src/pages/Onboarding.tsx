import { useId, useState, type SubmitEvent } from 'react';
import { useNavigate } from 'react-router';
import { LanguagePicker } from '../components/LanguagePicker';
import { MathText } from '../components/MathText';
import { useContent } from '../content/ContentProvider';
import type { ContentIndex } from '../content/load';
import { isMachineText, shown, type ShownText } from '../content/machine';
import { coveredEntries, isMeaningfulQuery, searchTopics, topicInfo } from '../content/topicSearch';
import type { Entry } from '../content/types';
import { isDemoMode } from '../demo/demo';
import { useI18n } from '../i18n/useT';
import { textDirection } from '../lib/dir';
import { useSession } from '../state/session';

/** Prepared languages, listed first while the search is empty. */
const PINNED = ['de', 'en', 'tr', 'es'] as const;
/** At most this many suggestions under the search box. */
const MAX_SUGGESTIONS = 3;

/** Topic title in the first wanted language: content topics, the fallback list, the concept name. */
function topicTitle(index: ContentIndex, entry: Entry, langs: readonly string[]): ShownText {
  const fromContent = index.content.topics?.find((t) => t.entry_id === entry.id);
  const info = topicInfo(index.content, entry);
  const title = shown(index.content, info.title, undefined, langs);
  if (title) {
    // Titles from content.json are English source text plus machine translations; the
    // fallback titles in topicSynonyms.ts are hand-written.
    const machine =
      fromContent?.title[title.lang] === title.text &&
      isMachineText(index.content, fromContent.translation_status, title.lang);
    return { ...title, auto: machine };
  }
  const concept = index.concepts.get(entry.concept);
  return (
    (concept ? shown(index.content, concept.name, concept.translation_status, langs) : null) ?? {
      text: entry.id,
      lang: 'en',
      auto: false,
    }
  );
}

export function Onboarding() {
  const { t, lang: uiLang, setLang } = useI18n();
  const content = useContent();
  const session = useSession();
  const { state } = session;
  const navigate = useNavigate();
  const ids = useId();

  const [think, setThink] = useState<string | null>(state.thinkLang);
  const [cls, setCls] = useState<string>(state.classLang);
  const [pickedId, setEntryId] = useState<string | null>(state.entryId);
  const [query, setQuery] = useState('');
  const [submitted, setSubmitted] = useState(false);

  if (content.status === 'loading') return <p role="status">{t('content.loading')}</p>;
  if (content.status === 'error') return <p role="alert">{t('content.error')}</p>;

  const { index } = content;
  const entries = coveredEntries(index.content);
  // `?demo=1`: the first covered topic is pre-selected (never started automatically).
  const entryId = pickedId ?? (isDemoMode() ? (entries[0]?.id ?? null) : null);
  const thinkMissing = submitted && think === null;
  const entryMissing = submitted && entryId === null;
  const titleLangs = [uiLang, think ?? '', cls, 'en'];
  const searching = isMeaningfulQuery(query);
  const matches = searching ? searchTopics(index.content, query).slice(0, MAX_SUGGESTIONS) : [];
  const best = matches[0];

  function onSubmit(e: SubmitEvent<HTMLFormElement>) {
    e.preventDefault();
    setSubmitted(true);
    if (think === null || entryId === null) return;
    session.setLanguages(think, cls);
    session.chooseEntry(entryId);
    void navigate('/exercise');
  }

  function titleNode(entry: Entry, className: string) {
    const title = topicTitle(index, entry, titleLangs);
    return (
      <span lang={title.lang} dir={textDirection(title.lang)} className={className}>
        {title.text}
        {title.auto ? (
          <span className="text-xs font-normal text-ink-muted"> · {t('translation.auto')}</span>
        ) : null}
      </span>
    );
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

        <fieldset className="flex flex-col gap-4" aria-describedby={`${ids}-entry-hint`}>
          <legend className="text-lg font-semibold text-ink">{t('onboarding.entry.legend')}</legend>
          <p id={`${ids}-entry-hint`} className="-mt-2 text-sm text-ink-muted">
            {t('onboarding.entry.hint')}
          </p>

          <div className="flex flex-col gap-1">
            <label htmlFor={`${ids}-search`} className="text-base font-medium text-ink">
              {t('onboarding.search.label')}
            </label>
            <input
              id={`${ids}-search`}
              type="search"
              value={query}
              placeholder={t('onboarding.search.placeholder')}
              autoComplete="off"
              onChange={(e) => {
                setQuery(e.target.value);
              }}
              onKeyDown={(e) => {
                // Enter searches; it never submits the form (the learner confirms a topic first).
                if (e.key === 'Enter') e.preventDefault();
              }}
              className="min-h-11 rounded-lg border-2 border-line bg-surface-raised px-3 py-2 text-base text-ink focus:border-primary"
            />
          </div>

          <div aria-live="polite" className="flex flex-col gap-3">
            {searching && best ? (
              <div
                className="flex flex-col gap-2 rounded-xl border-2 border-primary/60 bg-primary/5 p-4"
                data-testid="topic-suggestion"
              >
                <p className="text-base text-ink">
                  {t('onboarding.suggest.title', {
                    topic: topicTitle(index, best.entry, titleLangs).text,
                  })}
                </p>
                <p className="text-base text-ink">{t('onboarding.suggest.question')}</p>
                <button
                  type="button"
                  onClick={() => {
                    setEntryId(best.entry.id);
                  }}
                  aria-pressed={entryId === best.entry.id}
                  className="min-h-11 self-start rounded-lg border-2 border-primary px-4 py-2 text-base font-semibold text-primary hover:bg-primary/10"
                >
                  {t('onboarding.suggest.yes')}
                </button>
                {matches.length > 1 ? (
                  <p className="text-sm text-ink-muted">
                    {t('onboarding.suggest.also')}{' '}
                    {matches
                      .slice(1)
                      .map((m) => topicTitle(index, m.entry, titleLangs).text)
                      .join(', ')}
                  </p>
                ) : null}
              </div>
            ) : null}
            {searching && !best ? (
              <div
                className="flex flex-col gap-2 rounded-xl border-2 border-warn/60 bg-warn/5 p-4"
                data-testid="not-covered"
              >
                <h2 className="text-lg font-semibold text-ink">
                  {t('onboarding.notCovered.title')}
                </h2>
                <p className="text-base text-ink">
                  {t('onboarding.notCovered.body', { query: query.trim() })}
                </p>
              </div>
            ) : null}
          </div>

          <div className="flex flex-col gap-2">
            <h2 id={`${ids}-topics`} className="text-base font-semibold text-ink">
              {t('onboarding.topics.heading')}
            </h2>
            <ul aria-labelledby={`${ids}-topics`} className="flex flex-col gap-3">
              {entries.map((entry) => {
                const text = shown(index.content, entry.text, entry.translation_status, [
                  think ?? '',
                  uiLang,
                  cls,
                  entry.class_language,
                ]);
                const chosen = entryId === entry.id;
                return (
                  <li key={entry.id}>
                    <button
                      type="button"
                      aria-pressed={chosen}
                      data-entry={entry.id}
                      onClick={() => {
                        setEntryId(entry.id);
                      }}
                      className={`flex min-h-11 w-full flex-col items-start gap-1 rounded-xl border-2 bg-surface-raised p-4 text-start ${
                        chosen
                          ? 'border-primary bg-primary/5'
                          : 'border-line hover:border-primary/60'
                      }`}
                    >
                      <span className="flex w-full items-center justify-between gap-3">
                        {titleNode(entry, 'font-semibold text-ink')}
                        {chosen ? (
                          <span className="shrink-0 text-sm font-semibold text-primary">
                            <span aria-hidden="true">✓ </span>
                            {t('onboarding.topics.selected')}
                          </span>
                        ) : null}
                      </span>
                      {text ? (
                        <span
                          lang={text.lang}
                          dir={textDirection(text.lang)}
                          className="line-clamp-2 text-sm text-ink-muted"
                        >
                          <MathText text={text.text} />
                        </span>
                      ) : null}
                    </button>
                  </li>
                );
              })}
            </ul>
          </div>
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
