import { useEffect, useId, useMemo, useRef, useState } from 'react';
import { Link } from 'react-router';
import { ConceptCells, type CellNode, type CellTopic } from '../components/ConceptCells';
import { ConceptMap } from '../components/ConceptMap';
import { subgraphIds } from '../components/conceptMapLayout';
import { useContent } from '../content/ContentProvider';
import { TOPICS, topicOf } from '../content/topics';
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
  const [mapView, setMapView] = useState<'cells' | 'layers'>('cells');

  const index = content.status === 'ready' ? content.index : null;
  const entry = index && state.entryId ? index.entries.get(state.entryId) : undefined;
  const thinkLang = state.thinkLang ?? state.classLang;
  const nameLangs = [uiLang, thinkLang, state.classLang];

  const nodes = useMemo<CellNode[]>(() => {
    if (!index || !entry) return [];
    const inMap = new Set(subgraphIds(index.content.concepts, entry.concept));
    return index.content.concepts
      .filter((c) => inMap.has(c.id))
      .map((c) => ({
        id: c.id,
        prereqs: c.prereqs,
        topic: topicOf(c.id),
        name: conceptName(index, c.id, uiLang, thinkLang, state.classLang).text,
      }));
  }, [index, entry, uiLang, thinkLang, state.classLang]);

  // One bubble per topic on the map; a topic keeps its colour everywhere.
  const topics = useMemo<CellTopic[]>(() => {
    const present = new Set(nodes.map((n) => n.topic));
    return TOPICS.filter((topic) => present.has(topic)).map((topic) => ({
      id: topic,
      name: t(`topic.${topic}`),
      color: TOPICS.indexOf(topic) + 1,
    }));
  }, [nodes, t]);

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

  const rootId = d.outcome === 'concept' ? d.root : null;
  const mapLabels = {
    title: t('result.map.title'),
    root: t('result.map.root'),
    mastered: t('result.map.mastered'),
    open: t('result.map.open'),
    needs: (names: string) => t('result.map.needs', { names }),
  };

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
          <p className="text-sm text-ink-muted">
            {t('result.confidence', { percent: Math.round(d.confidence * 100) })}
          </p>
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
        <h2 id={`${ids}-map`} className="text-lg font-semibold text-ink">
          {t('result.map.heading')}
        </h2>
        <div
          role="group"
          aria-label={t('result.map.view.label')}
          className="inline-flex self-start rounded-lg border-2 border-line bg-surface-raised p-1"
        >
          {(['cells', 'layers'] as const).map((view) => (
            <button
              key={view}
              type="button"
              aria-pressed={mapView === view}
              onClick={() => {
                setMapView(view);
              }}
              className={`rounded-md px-3 py-1 text-sm font-medium ${
                mapView === view ? 'bg-primary text-surface-raised' : 'text-ink hover:bg-surface'
              }`}
            >
              {t(`result.map.view.${view}`)}
            </button>
          ))}
        </div>
        <div className="rounded-xl border-2 border-line bg-surface-raised p-2 sm:p-4">
          {mapView === 'cells' ? (
            <ConceptCells
              concepts={nodes}
              topics={topics}
              rootId={rootId}
              mastered={d.mastered}
              dir={uiDir}
              labels={{
                ...mapLabels,
                pause: t('result.map.pause'),
                play: t('result.map.play'),
                drag: t('result.map.drag'),
              }}
            />
          ) : (
            <ConceptMap
              concepts={nodes}
              rootId={rootId}
              mastered={d.mastered}
              dir={uiDir}
              labels={mapLabels}
            />
          )}
        </div>
      </section>
    </section>
  );
}

export default Result;
