import { useId, useMemo } from 'react';
import { ClassHeatmap, type HeatmapNode } from '../components/teacher/ClassHeatmap';
import { useContent } from '../content/ContentProvider';
import { useI18n } from '../i18n/useT';
import { simulateClass } from '../teacher/simulateClass';
import { conceptName } from './flow';

const CARD = 'flex flex-col gap-1 rounded-xl border-2 border-line bg-surface-raised p-4';

/**
 * Teacher view (F7): a simulated class with sample data only. Everything is computed
 * in the browser from a fixed seed with the engine; nothing is fetched or stored.
 */
export default function Teacher() {
  const { t, lang: uiLang, dir } = useI18n();
  const content = useContent();
  const ids = useId();
  const index = content.status === 'ready' ? content.index : null;

  // Works with any content: every entry gets learners; no entries means nothing to simulate.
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
        <h1 id={`${ids}-title`} className="text-2xl font-bold text-ink sm:text-3xl">
          {t('teacher.title')}
        </h1>
        <strong className="rounded-full border-2 border-warn bg-warn/10 px-3 py-1 text-sm font-bold text-warn uppercase">
          {t('teacher.sampleBadge')}
        </strong>
      </div>
      {summary ? (
        <p className="text-base text-ink" data-testid="sample-note">
          {t('teacher.sampleNote', { count: summary.size })}
        </p>
      ) : null}
    </header>
  );

  if (content.status === 'loading') return <p role="status">{t('content.loading')}</p>;
  if (content.status === 'error') return <p role="alert">{t('content.error')}</p>;
  if (index && index.content.entries.length === 0) return <p role="status">{t('teacher.empty')}</p>;
  if (!index || !summary) return <p role="status">{t('teacher.loading')}</p>;

  const total = summary.size;
  const percent = (share: number) => t('teacher.percent', { percent: Math.round(share * 100) });
  const name = (id: string) => conceptName(index, id, uiLang).text;
  const first = summary.reteachOrder[0];

  return (
    <section aria-labelledby={`${ids}-title`} className="flex flex-col gap-6">
      {heading}

      <section aria-labelledby={`${ids}-glance`} className="flex flex-col gap-3">
        <h2 id={`${ids}-glance`} className="text-lg font-semibold text-ink">
          {t('teacher.summary.heading')}
        </h2>
        <dl className="grid grid-cols-1 gap-3 sm:grid-cols-2 lg:grid-cols-4">
          <div className={CARD} data-testid="reteach-first">
            <dt className="text-sm font-semibold text-ink-muted">{t('teacher.reteach.label')}</dt>
            {first ? (
              <>
                <dd className="text-xl font-bold text-ink">{name(first.conceptId)}</dd>
                <dd className="text-sm text-ink">
                  {t('teacher.reteach.detail', { count: first.count, total })}
                </dd>
              </>
            ) : (
              <dd className="text-base text-ink">{t('teacher.reteach.none')}</dd>
            )}
          </div>
          <div className={CARD} data-testid="language-support">
            <dt className="text-sm font-semibold text-ink-muted">{t('teacher.language.label')}</dt>
            <dd className="text-xl font-bold text-ink">{percent(summary.languageBarrierShare)}</dd>
            <dd className="text-sm text-ink">
              {t('teacher.language.detail', { count: summary.languageBarrierCount, total })}
            </dd>
          </div>
          <div className={CARD} data-testid="no-gap">
            <dt className="text-sm font-semibold text-ink-muted">{t('teacher.noGap.label')}</dt>
            <dd className="text-xl font-bold text-ink">{percent(summary.groups.none / total)}</dd>
            <dd className="text-sm text-ink">
              {t('teacher.noGap.detail', { count: summary.groups.none, total })}
            </dd>
          </div>
          <div className={CARD} data-testid="unclear">
            <dt className="text-sm font-semibold text-ink-muted">{t('teacher.unclear.label')}</dt>
            <dd className="text-xl font-bold text-ink">
              {percent(summary.groups.unclear / total)}
            </dd>
            <dd className="text-sm text-ink">
              {t('teacher.unclear.detail', { count: summary.groups.unclear, total })}
            </dd>
          </div>
        </dl>
      </section>

      {summary.reteachOrder.length > 0 ? (
        <section aria-labelledby={`${ids}-order`} className="flex flex-col gap-3">
          <h2 id={`${ids}-order`} className="text-lg font-semibold text-ink">
            {t('teacher.order.heading')}
          </h2>
          <ol
            className="list-decimal space-y-1 ps-6 text-base text-ink"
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
        <h2 id={`${ids}-map`} className="text-lg font-semibold text-ink">
          {t('teacher.map.heading')}
        </h2>
        <p className="text-base text-ink">{t('teacher.map.intro')}</p>
        <div className="rounded-xl border-2 border-line bg-surface-raised p-2 sm:p-4">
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
