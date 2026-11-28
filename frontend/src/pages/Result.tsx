import { useEffect, useId, useMemo, useRef } from 'react';
import { Link } from 'react-router';
import { ConceptMap, type ConceptMapNode } from '../components/ConceptMap';
import { subgraphIds } from '../components/conceptMapLayout';
import { useContent } from '../content/ContentProvider';
import { useI18n } from '../i18n/useT';
import { useSession } from '../state/session';
import {
  BTN_PRIMARY,
  BTN_SECONDARY,
  conceptName,
  languageBarrierLikely,
  languageName,
  nextAfterResult,
} from './flow';

const NEXT_KEY = {
  '/repair': 'result.next.repair',
  '/words': 'result.next.words',
  '/retry': 'result.next.retry',
} as const;

/** Result: the concept map lights up, plus a plain-language summary. */
export function Result() {
  const { t, lang: uiLang, dir: uiDir } = useI18n();
  const content = useContent();
  const { state } = useSession();
  const ids = useId();
  const headingRef = useRef<HTMLHeadingElement>(null);

  const index = content.status === 'ready' ? content.index : null;
  const entry = index && state.entryId ? index.entries.get(state.entryId) : undefined;
  const thinkLang = state.thinkLang ?? state.classLang;
  const nameLangs = [uiLang, thinkLang, state.classLang];

  const nodes = useMemo<ConceptMapNode[]>(() => {
    if (!index || !entry) return [];
    const inMap = new Set(subgraphIds(index.content.concepts, entry.concept));
    return index.content.concepts
      .filter((c) => inMap.has(c.id))
      .map((c) => ({
        id: c.id,
        prereqs: c.prereqs,
        name: conceptName(index, c.id, uiLang, thinkLang, state.classLang).text,
      }));
  }, [index, entry, uiLang, thinkLang, state.classLang]);

  useEffect(() => {
    headingRef.current?.focus();
  }, []);

  if (content.status === 'loading') return <p role="status">{t('content.loading')}</p>;
  if (content.status === 'error') return <p role="alert">{t('content.error')}</p>;

  const d = state.diagnosis;
  if (!d || !entry || !index) {
    return (
      <section className="flex flex-col gap-4">
        <p>{t('result.noDiagnosis')}</p>
        <Link to="/" className={`${BTN_PRIMARY} self-start`}>
          {t('result.startLink')}
        </Link>
      </section>
    );
  }

  const rootName = d.root ? conceptName(index, d.root, ...nameLangs).text : null;
  const classLangName = languageName(state.classLang, uiLang);
  const thinkLangName = languageName(thinkLang, uiLang);
  const next = nextAfterResult(d.outcome);
  const alsoLanguage =
    d.outcome === 'concept' && languageBarrierLikely(d) && thinkLang !== state.classLang;

  // No question could be asked: nothing is claimed, and there is no "next step" (A7 guard).
  const unknown = d.outcome === 'unknown';
  let summary: string;
  let detail: string;
  if (unknown) {
    summary = t('result.summary.unknown');
    detail = t('result.summary.unknownDetail');
  } else if (d.outcome === 'concept' && rootName) {
    summary = t('result.summary.concept', { concept: rootName });
    detail = t('result.summary.conceptDetail');
  } else if (d.outcome === 'language') {
    summary = t('result.summary.language');
    detail = t('result.summary.languageDetail', { language: classLangName });
  } else {
    summary = t('result.summary.none');
    detail = t('result.summary.noneDetail');
  }

  let reflection: string | null = null;
  if (unknown) {
    reflection = null;
  } else if (state.reflection === 'not_sure') {
    reflection = t('result.reflection.notSure');
  } else if (state.reflection) {
    const guess = conceptName(index, state.reflection, ...nameLangs).text;
    if (d.outcome === 'concept' && rootName) {
      reflection =
        state.reflection === d.root
          ? t('result.reflection.match', { guess })
          : t('result.reflection.other', { guess, concept: rootName });
    } else if (d.outcome === 'language') {
      reflection = t('result.reflection.otherLanguage', { guess });
    } else {
      reflection = t('result.reflection.otherNone', { guess });
    }
  }

  return (
    <section aria-labelledby={`${ids}-title`} className="flex flex-col gap-6">
      <header className="flex flex-col gap-3">
        <h1
          id={`${ids}-title`}
          ref={headingRef}
          tabIndex={-1}
          className="text-2xl font-bold text-ink sm:text-3xl"
        >
          {t('result.title')}
        </h1>
        <div className="flex flex-col gap-2 rounded-xl border-2 border-line bg-surface-raised p-4 sm:p-6">
          <p className="text-xl font-semibold text-ink" data-testid="result-summary">
            {summary}
          </p>
          <p className="text-base text-ink">{detail}</p>
          {alsoLanguage ? (
            <p className="text-base text-ink">
              {t('result.summary.alsoLanguage', { language: thinkLangName })}
            </p>
          ) : null}
          {unknown ? null : (
            <p className="text-sm text-ink-muted">
              {t('result.confidence', { percent: Math.round(d.confidence * 100) })}
            </p>
          )}
        </div>
        {reflection ? (
          <aside aria-labelledby={`${ids}-guess`} className="rounded-xl bg-primary/10 p-4">
            <h2 id={`${ids}-guess`} className="text-sm font-semibold text-ink-muted">
              {t('result.reflection.title')}
            </h2>
            <p className="text-base text-ink">{reflection}</p>
          </aside>
        ) : null}
      </header>

      <div className="flex flex-wrap items-center gap-3">
        {unknown ? (
          <Link to="/" className={BTN_PRIMARY}>
            {t('result.startLink')}
          </Link>
        ) : (
          <Link to={next} className={BTN_PRIMARY}>
            {t(NEXT_KEY[next])}
          </Link>
        )}
        {alsoLanguage ? (
          <Link to="/words" className={BTN_SECONDARY}>
            {t('result.wordsLink')}
          </Link>
        ) : null}
      </div>

      {unknown ? null : (
        <section aria-labelledby={`${ids}-map`} className="flex flex-col gap-3">
          <h2 id={`${ids}-map`} className="text-lg font-semibold text-ink">
            {t('result.map.heading')}
          </h2>
          <div className="rounded-xl border-2 border-line bg-surface-raised p-2 sm:p-4">
            <ConceptMap
              concepts={nodes}
              rootId={d.outcome === 'concept' ? d.root : null}
              mastered={d.mastered}
              dir={uiDir}
              labels={{
                title: t('result.map.title'),
                root: t('result.map.root'),
                mastered: t('result.map.mastered'),
                open: t('result.map.open'),
                needs: (names) => t('result.map.needs', { names }),
              }}
            />
          </div>
        </section>
      )}
    </section>
  );
}

export default Result;
