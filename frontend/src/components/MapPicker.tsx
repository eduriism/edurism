import { useId, useState } from 'react';
import { covered, type GraphIndex, type Level } from '../content/graph';
import { graphText } from '../content/graphText';
import { useI18n } from '../i18n/useT';
import { textDirection } from '../lib/dir';
import { MathText } from './MathText';

const LEVELS: readonly Level[] = ['school', 'high_school', 'university'];

/**
 * Pick where to start on the concept map yourself: level → area → concept. Only concepts with
 * exercises are offered. Used when intake is off, failed, or the learner prefers it.
 */
export function MapPicker({
  index,
  langs,
  open,
  starting,
  onPick,
}: {
  index: GraphIndex;
  langs: readonly (string | null)[];
  open: boolean;
  starting: string | null;
  onPick: (conceptId: string) => void;
}) {
  const { t } = useI18n();
  const ids = useId();
  const [level, setLevel] = useState<Level>('school');
  const areas = index.graph.areas.filter((a) => a.level === level);
  const byArea = new Map<string, string[]>();
  for (const c of index.graph.concepts) {
    if (c.level !== level || !covered(index, c.id)) continue;
    const list = byArea.get(c.area) ?? [];
    list.push(c.id);
    byArea.set(c.area, list);
  }

  return (
    <details
      className="flex flex-col gap-4 border-t border-mist pt-8"
      open={open}
      data-testid="map-picker"
    >
      <summary className="cursor-pointer text-step-1 font-semibold text-navy">
        {t('start.map.title')}
      </summary>
      <p className="mt-3 text-base text-slate">{t('start.map.hint')}</p>
      <div role="tablist" aria-label={t('start.level.label')} className="mt-4 flex flex-wrap gap-2">
        {LEVELS.map((lv) => (
          <button
            key={lv}
            type="button"
            role="tab"
            aria-selected={level === lv}
            id={`${ids}-tab-${lv}`}
            className={level === lv ? 'btn-primary' : 'btn-secondary'}
            onClick={() => {
              setLevel(lv);
            }}
          >
            {t(`start.level.${lv}`)}
          </button>
        ))}
      </div>
      <ul
        className="mt-4 flex flex-col gap-2"
        role="tabpanel"
        aria-labelledby={`${ids}-tab-${level}`}
      >
        {areas.map((area) => {
          const concepts = byArea.get(area.id) ?? [];
          if (concepts.length === 0) return null;
          const title = graphText(area.title, area.translation_status, langs);
          return (
            <li key={area.id}>
              <details className="rounded-2xl border-2 border-mist bg-white px-4 py-3">
                <summary className="cursor-pointer font-semibold text-navy">
                  <span lang={title?.lang}>{title?.text ?? area.id}</span>{' '}
                  <span className="text-sm font-normal text-slate">({concepts.length})</span>
                </summary>
                <ul className="mt-3 flex flex-col gap-2">
                  {concepts.map((cid) => {
                    const c = index.concepts.get(cid);
                    if (!c) return null;
                    const name = graphText(c.name, c.translation_status, langs);
                    return (
                      <li key={cid}>
                        <button
                          type="button"
                          data-concept={cid}
                          disabled={starting !== null}
                          className="w-full rounded-xl px-3 py-2 text-start text-navy hover:bg-cloud"
                          onClick={() => {
                            onPick(cid);
                          }}
                        >
                          <span lang={name?.lang} dir={name ? textDirection(name.lang) : undefined}>
                            <MathText text={name?.text ?? cid} />
                          </span>
                          {starting === cid ? ` · ${t('common.loading')}` : null}
                        </button>
                      </li>
                    );
                  })}
                </ul>
              </details>
            </li>
          );
        })}
      </ul>
    </details>
  );
}
