import { useEffect, useId, useMemo } from 'react';
import { ClassHeatmap, type HeatmapNode } from '../components/teacher/ClassHeatmap';
import { useContent, useContentApi } from '../content/ContentProvider';
import { covered } from '../content/graph';
import { useI18n } from '../i18n/useT';
import { simulateClass } from '../teacher/simulateClass';
import { anyNameAuto, conceptName } from './flow';

/** Sample-class steps for the teacher view (v3), first one with exercises wins. */
const TEACHER_CONCEPTS = ['ccss_5_nf_a_1', 'ccss_8_ee_c_7_b'];

const CARD = 'flex flex-col gap-1 border-t-2 border-navy pt-4';

/**
 * Teacher view (F7): a simulated class with sample data only. Everything is computed
 * in the browser from a fixed seed with the engine; nothing is fetched or stored.
 */
export default function Teacher() {
  const { t, lang: uiLang, dir } = useI18n();
  const content = useContent();
  const ids = useId();
  const index = content.status === 'ready' ? content.index : null;

  // v3 without a session yet: the sample class works on one example step of the map.
  const { graph, openSession } = useContentApi();
  const needsPack = index !== null && index.content.entries.length === 0;
  useEffect(() => {
    if (!needsPack || graph.status !== 'ready') return;
    const g = graph.index;
    const concept =
      TEACHER_CONCEPTS.find((c) => covered(g, c)) ??
      g.graph.concepts.find((c) => covered(g, c.id))?.id;
    if (concept) void openSession({ concept, seed: 2026, classLang: 'de' });
  }, [needsPack, graph, openSession]);

  const summary = useMemo(
    () => (index && index.content.entries.length > 0 ? simulateClass(index.content) : null),
    [index],
  );

  const nodes = useMemo<HeatmapNode[]>(() => {
    if (!index || !summary) return [];
    const counts = new Map(summary.rootCounts.map((c) => [c.conceptId, c.count]));
    const inMap = new Set(summary.mapConceptIds);
    return index.content.concepts
      .filter((c) => inMap.has(c.id))
      .map((c) => ({
        id: c.id,
        prereqs: c.prereqs,
        name: conceptName(index, c.id, uiLang).text,
        count: counts.get(c.id) ?? 0,
      }));
  }, [index, summary, uiLang]);

  const heading = (
    <header className="flex flex-col gap-3">
      <div className="flex flex-wrap items-center gap-3">
        <h1 id={`${ids}-title`} className="page-title">
          {t('teacher.title')}
        </h1>
        <strong className="rounded-full bg-mist px-3 py-1 text-sm font-medium text-navy">
          {t('teacher.sampleBadge')}
        </strong>
      </div>
      {summary ? (
        <p className="text-base text-navy" data-testid="sample-note">
          {t('teacher.sampleNote', { count: summary.size })}
        </p>
      ) : null}
      {index && summary && anyNameAuto(index, summary.mapConceptIds, uiLang) ? (
        <p className="text-sm text-slate" data-testid="names-auto">
          {t('result.map.namesAuto')}
        </p>
      ) : null}
    </header>
  );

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
  if (!index || !summary) return <p role="status">{t('teacher.loading')}</p>;

  const total = summary.size;
  const percent = (share: number) => t('teacher.percent', { percent: Math.round(share * 100) });
  const name = (id: string) => conceptName(index, id, uiLang).text;
  const first = summary.reteachOrder[0];

  return (
    <section
      aria-labelledby={`${ids}-title`}
      className="mx-auto flex w-full max-w-5xl flex-col gap-10 px-5 py-10 sm:py-14"
    >
      {heading}

      <section aria-labelledby={`${ids}-glance`} className="flex flex-col gap-3">
        <h2 id={`${ids}-glance`} className="text-step-1 font-semibold text-navy">
          {t('teacher.summary.heading')}
        </h2>
        <dl className="grid grid-cols-1 gap-6 sm:grid-cols-2 lg:grid-cols-4">
          <div className={CARD} data-testid="reteach-first">
            <dt className="text-sm font-semibold text-slate">{t('teacher.reteach.label')}</dt>
            {first ? (
              <>
                <dd className="text-step-2 font-semibold text-navy">{name(first.conceptId)}</dd>
                <dd className="text-sm text-navy">
                  {t('teacher.reteach.detail', { count: first.count, total })}
                </dd>
              </>
            ) : (
              <dd className="text-base text-navy">{t('teacher.reteach.none')}</dd>
            )}
          </div>
          <div className={CARD} data-testid="language-support">
            <dt className="text-sm font-semibold text-slate">{t('teacher.language.label')}</dt>
            <dd className="text-step-2 font-semibold text-navy">
              {percent(summary.languageBarrierShare)}
            </dd>
            <dd className="text-sm text-navy">
              {t('teacher.language.detail', { count: summary.languageBarrierCount, total })}
            </dd>
          </div>
          <div className={CARD} data-testid="no-gap">
            <dt className="text-sm font-semibold text-slate">{t('teacher.noGap.label')}</dt>
            <dd className="text-step-2 font-semibold text-navy">
              {percent(summary.groups.none / total)}
            </dd>
            <dd className="text-sm text-navy">
              {t('teacher.noGap.detail', { count: summary.groups.none, total })}
            </dd>
          </div>
          <div className={CARD} data-testid="unclear">
            <dt className="text-sm font-semibold text-slate">{t('teacher.unclear.label')}</dt>
            <dd className="text-step-2 font-semibold text-navy">
              {percent(summary.groups.unclear / total)}
            </dd>
            <dd className="text-sm text-navy">
              {t('teacher.unclear.detail', { count: summary.groups.unclear, total })}
            </dd>
          </div>
        </dl>
      </section>

      {summary.reteachOrder.length > 0 ? (
        <section aria-labelledby={`${ids}-order`} className="flex flex-col gap-3">
          <h2 id={`${ids}-order`} className="text-step-1 font-semibold text-navy">
            {t('teacher.order.heading')}
          </h2>
          <ol
            className="list-decimal space-y-1 ps-6 text-base text-navy"
            data-testid="reteach-order"
          >
            {summary.reteachOrder.map((c) => (
              <li key={c.conceptId}>
                {t('teacher.order.item', { concept: name(c.conceptId), count: c.count, total })}
              </li>
            ))}
          </ol>
        </section>
      ) : null}

      <section aria-labelledby={`${ids}-map`} className="flex flex-col gap-3">
        <h2 id={`${ids}-map`} className="text-step-1 font-semibold text-navy">
          {t('teacher.map.heading')}
        </h2>
        <p className="text-base text-navy">{t('teacher.map.intro')}</p>

        <div className="rounded-3xl border-2 border-mist bg-white p-3 sm:p-5">
          <ClassHeatmap
            nodes={nodes}
            total={total}
            dir={dir}
            labels={{
              tableCaption: t('teacher.table.caption'),
              concept: t('teacher.table.concept'),
              learners: t('teacher.table.learners'),
              share: t('teacher.table.share'),
              legendNone: t('teacher.map.legendNone'),
              legendMany: t('teacher.map.legendMany'),
              percent: (p) => t('teacher.percent', { percent: p }),
            }}
          />
        </div>
      </section>
    </section>
  );
}
