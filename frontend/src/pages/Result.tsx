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

  const d = state.diagnosis;
  if (!d || !entry || !index) {
    return (
      <section className="flow">
        <p>{t('result.noDiagnosis')}</p>
        <Link to="/start" className={`${BTN_PRIMARY} self-start`}>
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

  let summary: string;
  let detail: string;
  if (d.outcome === 'concept' && rootName) {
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
  if (state.reflection === 'not_sure') {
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
    <section aria-labelledby={`${ids}-title`} className="flow step-enter">
      <header className="flex flex-col gap-3">
        <h1 id={`${ids}-title`} ref={headingRef} tabIndex={-1} className="page-title">
          {t('result.title')}
        </h1>
        <div className="flex flex-col gap-4 rounded-3xl bg-navy p-6 text-cloud sm:p-8">
          <p
            className="flex items-start gap-4 text-step-2 leading-snug font-semibold sm:text-step-3"
            data-testid="result-summary"
          >
            <span
              aria-hidden="true"
              className={`mt-1.5 inline-block size-7 shrink-0 rounded-full border-[7px] sm:mt-2.5 ${
                d.outcome === 'language' ? 'border-coral' : 'border-lime'
              }`}
            />
            <span>{summary}</span>
          </p>
          <p className="text-lg leading-relaxed text-cloud">{detail}</p>
          {alsoLanguage ? (
            <p className="text-base leading-relaxed text-navy-tint">
              {t('result.summary.alsoLanguage', { language: thinkLangName })}
            </p>
          ) : null}
          <p className="text-sm text-navy-tint">
            {t('result.confidence', { percent: Math.round(d.confidence * 100) })}
          </p>
        </div>
        {reflection ? (
          <aside
            aria-labelledby={`${ids}-guess`}
            className="flex flex-col gap-1 border-s-2 border-mist ps-4"
          >
            <h2 id={`${ids}-guess`} className="text-sm font-semibold text-slate">
              {t('result.reflection.title')}
            </h2>
            <p className="text-base text-navy">{reflection}</p>
          </aside>
        ) : null}
      </header>

      <div className="flex flex-wrap items-center gap-3">
        <Link to={next} className={BTN_PRIMARY}>
          {t(NEXT_KEY[next])}
        </Link>
        {alsoLanguage ? (
          <Link to="/words" className={BTN_SECONDARY}>
            {t('result.wordsLink')}
          </Link>
        ) : null}
      </div>

      <section aria-labelledby={`${ids}-map`} className="flex flex-col gap-3">
        <h2 id={`${ids}-map`} className="text-step-1 font-semibold text-navy">
          {t('result.map.heading')}
        </h2>
        <div className="rounded-3xl border-2 border-mist bg-white p-3 sm:p-5">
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
    </section>
  );
}

export default Result;
