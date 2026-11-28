import { useEffect, useId, useRef, useState, type SubmitEvent } from 'react';
import { useNavigate } from 'react-router';
import { LanguagePicker } from '../components/LanguagePicker';
import { useContent } from '../content/ContentProvider';
import type { ContentIndex } from '../content/load';
import { preparedLanguages, shown } from '../content/machine';
import { coveredEntries, searchTopics, topicInfo } from '../content/topicSearch';
import type { Entry } from '../content/types';
import { useI18n } from '../i18n/useT';
import { textDirection } from '../lib/dir';
import { useSession } from '../state/session';

/** Prepared languages, listed first while the search is empty. */
const PINNED = ['de', 'en', 'tr', 'es'] as const;

/** What the local topic search found for the learner's words. */
type Search =
  null | { kind: 'match'; best: string; others: string[] } | { kind: 'none'; query: string };

/** Title of an entry's topic in the best language, with its "auto-translated" flag. */
function topicTitle(index: ContentIndex, entry: Entry, langs: readonly (string | null)[]) {
  const content = index.content;
  const topic = content.topics?.find((tp) => tp.entry_id === entry.id);
  const title = topicInfo(content, entry).title;
  const hit = shown(content, title, topic?.translation_status, langs);
  if (hit) return hit;
  const concept = index.concepts.get(entry.concept);
  return concept ? shown(content, concept.name, concept.translation_status, langs) : null;
}

/**
 * Start: the learner names what they're stuck on in maths and their two languages.
 * The words are matched against the covered topics right here in the browser (keywords and
 * synonyms, no AI, no network). The match is only a suggestion: the learner confirms it or
 * picks another topic from the full list, which is always shown.
 */
export function Start() {
  const { t, lang: uiLang, setLang } = useI18n();
  const content = useContent();
  const session = useSession();
  const { state } = session;
  const navigate = useNavigate();
  const ids = useId();

  const [problem, setProblemText] = useState(state.problemText ?? '');
  const [think, setThink] = useState<string | null>(state.thinkLang);
  const [cls, setCls] = useState<string | null>(state.classLang);
  const [submitted, setSubmitted] = useState(false);
  const [search, setSearch] = useState<Search>(null);
  const [topicNeedsLang, setTopicNeedsLang] = useState(false);
  const resultRef = useRef<HTMLHeadingElement>(null);

  useEffect(() => {
    if (search !== null) resultRef.current?.focus();
  }, [search]);

  if (content.status === 'loading')
    return (
      <div className="flow">
        <p role="status">{t('content.loading')}</p>
      </div>
    );
  if (content.status === 'error')
    return (
      <div className="flow">
        <p role="alert">{t('content.error')}</p>
      </div>
    );

  const { index } = content;
  const topics = coveredEntries(index.content);
  // The class language: only languages the content is shipped in (no AI during a diagnosis).
  const classCodes = preparedLanguages(index.content);
  // A stored class language without prepared content (e.g. from an older session) is cleared:
  // the learner picks again.
  const clsValue = cls !== null && classCodes.includes(cls) ? cls : null;
  const classMissing = (submitted || topicNeedsLang) && clsValue === null;
  const titleLangs = [uiLang, think, cls];
  const thinkMissing = (submitted || topicNeedsLang) && think === null;
  const problemMissing = submitted && problem.trim() === '';

  function begin(entryId: string) {
    if (think === null || clsValue === null) {
      setTopicNeedsLang(true);
      return;
    }
    const text = problem.trim();
    session.setLanguages(think, clsValue);
    session.setProblem(text === '' ? null : text);
    session.chooseEntry(entryId);
    void navigate('/exercise');
  }

  function onSubmit(e: SubmitEvent<HTMLFormElement>) {
    e.preventDefault();
    setSubmitted(true);
    const query = problem.trim();
    if (query === '') return;
    const matches = searchTopics(index.content, query);
    const [best, ...others] = matches;
    setSearch(
      best
        ? { kind: 'match', best: best.entry.id, others: others.map((m) => m.entry.id) }
        : { kind: 'none', query },
    );
  }

  const topicButton = (entry: Entry, compact = false) => {
    const title = topicTitle(index, entry, titleLangs);
    return (
      <button
        type="button"
        data-topic={entry.id}
        onClick={() => {
          begin(entry.id);
        }}
        className={
          compact
            ? 'btn-secondary'
            : 'group flex w-full flex-col items-start gap-1 rounded-2xl border-2 border-mist bg-white px-5 py-4 text-start transition-colors hover:border-navy'
        }
      >
        <span
          lang={title?.lang}
          dir={title ? textDirection(title.lang) : undefined}
          className="font-semibold text-navy"
        >
          {title?.text ?? entry.id}
        </span>
        {title?.auto ? (
          <span className={compact ? 'text-sm font-normal' : 'text-sm text-slate'}>
            {compact ? `(${t('translation.auto')})` : t('translation.auto')}
          </span>
        ) : null}
      </button>
    );
  };

  const bestEntry = search?.kind === 'match' ? index.entries.get(search.best) : undefined;
  const bestTitle = bestEntry ? topicTitle(index, bestEntry, titleLangs) : null;

  return (
    <div className="flow step-enter">
      <header className="flex flex-col gap-3">
        <h1 id={`${ids}-title`} className="page-title">
          {t('start.title')}
        </h1>
        <p className="lead">{t('start.intro')}</p>
      </header>

      <form
        onSubmit={onSubmit}
        noValidate
        aria-labelledby={`${ids}-title`}
        className="flex flex-col gap-8"
      >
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
            <p role="alert" className="text-base text-coral-ink">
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
          value={clsValue}
          pinned={PINNED}
          codes={classCodes}
          onChange={setCls}
        />
        {classMissing ? (
          <p role="alert" className="-mt-6 text-base text-coral-ink">
            {t('onboarding.classLang.missing')}
          </p>
        ) : null}

        <div className="flex flex-col gap-2">
          <label htmlFor={`${ids}-problem`} className="text-lg font-semibold text-navy">
            {t('start.problem.label')}
          </label>
          <p id={`${ids}-problem-hint`} className="text-base text-slate">
            {t('start.problem.hint')}
          </p>
          <textarea
            id={`${ids}-problem`}
            rows={3}
            value={problem}
            dir="auto"
            placeholder={t('start.problem.placeholder')}
            aria-invalid={problemMissing}
            aria-describedby={`${ids}-problem-hint${problemMissing ? ` ${ids}-problem-error` : ''}`}
            onChange={(e) => {
              setProblemText(e.target.value);
            }}
            className="field mt-1 min-h-24 resize-y leading-relaxed"
          />
          {problemMissing ? (
            <p id={`${ids}-problem-error`} role="alert" className="text-base text-coral-ink">
              {t('start.problem.missing')}
            </p>
          ) : null}
        </div>

        <div className="flex flex-col items-start gap-3">
          <button type="submit" className="btn-primary min-h-14 px-8 text-lg">
            {t('start.submit')}
          </button>
          <p className="text-sm text-slate">{t('landing.privacy')}</p>
        </div>
      </form>

      {search?.kind === 'match' && bestEntry ? (
        <section
          aria-labelledby={`${ids}-result`}
          className="flex flex-col gap-4 rounded-3xl border-2 border-navy bg-white p-5 sm:p-7"
          data-testid="topic-suggestion"
        >
          <h2
            id={`${ids}-result`}
            ref={resultRef}
            tabIndex={-1}
            className="text-step-1 font-semibold text-navy"
          >
            {t('start.suggest.title', { topic: bestTitle?.text ?? bestEntry.id })}
          </h2>
          {bestTitle?.auto ? (
            <p className="-mt-2 text-sm text-slate">{t('translation.auto')}</p>
          ) : null}
          <p className="text-base text-navy">{t('start.suggest.question')}</p>
          <button
            type="button"
            onClick={() => {
              begin(bestEntry.id);
            }}
            className="btn-primary self-start"
          >
            {t('start.suggest.yes')}
          </button>
          {search.others.length > 0 ? (
            <div className="flex flex-col gap-2">
              <p className="text-sm font-medium text-slate">{t('start.suggest.also')}</p>
              <ul className="flex flex-wrap gap-2">
                {search.others.map((id) => {
                  const entry = index.entries.get(id);
                  return entry ? <li key={id}>{topicButton(entry, true)}</li> : null;
                })}
              </ul>
            </div>
          ) : null}
          <p className="text-sm text-slate">{t('start.suggest.orList')}</p>
        </section>
      ) : null}

      {search?.kind === 'none' ? (
        <section
          aria-labelledby={`${ids}-result`}
          className="flex flex-col gap-2 rounded-3xl border-s-4 border-coral bg-white p-5 sm:p-7"
          data-testid="topic-not-covered"
        >
          <h2
            id={`${ids}-result`}
            ref={resultRef}
            tabIndex={-1}
            className="text-step-1 font-semibold text-navy"
          >
            {t('start.notCovered.title')}
          </h2>
          <p className="text-base text-navy">
            {t('start.notCovered.body', { query: search.query })}
          </p>
        </section>
      ) : null}

      <section
        aria-labelledby={`${ids}-topics`}
        className="flex flex-col gap-4 border-t border-mist pt-8"
      >
        <div className="flex flex-col gap-1">
          <h2 id={`${ids}-topics`} className="text-step-1 font-semibold text-navy">
            {t('start.topics.title')}
          </h2>
          <p className="text-base text-slate">{t('start.topics.hint')}</p>
        </div>
        <ul className="flex flex-col gap-3" data-testid="covered-topics">
          {topics.map((entry) => (
            <li key={entry.id}>{topicButton(entry)}</li>
          ))}
        </ul>
      </section>
    </div>
  );
}

export default Start;
