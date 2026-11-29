import { useId } from 'react';
import { useGraph } from '../content/ContentProvider';
import type { SourceRecord } from '../content/graph';
import { useI18n } from '../i18n/useT';

/** Shown when the app runs on a static v2 pack (no graph.json with its source registry). */
const STATIC_SOURCES: SourceRecord[] = [
  {
    id: 'coherence_map',
    name: 'Math Coherence Map (Learning Commons Knowledge Graph v1.17.0)',
    url: 'https://docs.learningcommons.org/knowledge-graph/datasets/math-coherence-map',
    license: 'CC BY 4.0',
    attribution:
      'Knowledge Graph is provided by Learning Commons under the CC BY-4.0 license. Learning Commons received learning progressions under CC0 from Student Achievement Partners. Common Core Mathematics standards provided by Common Good Learning Tools available at https://corestandards.org/wp-content/uploads/2023/09/Math_Standards1.pdf. Common Core State Standards © NGA Center and CCSSO.',
  },
];

/**
 * Our own registry record (`edurism`: questions written for Edurism) is not an external source,
 * so the credits list only the external works we build on and their licences.
 */
const OWN_SOURCE_IDS: ReadonlySet<string> = new Set(['edurism']);

/**
 * Sources and licences: every attribution notice, in one place (linked from the footer and
 * from each question's "Source" note), so the learning screens stay free of licence text.
 * Notices are legal text and stay in English.
 */
export default function Credits() {
  const { t } = useI18n();
  const graph = useGraph();
  const ids = useId();
  const sources = (graph.status === 'ready' ? graph.index.graph.sources : STATIC_SOURCES).filter(
    (s) => !OWN_SOURCE_IDS.has(s.id),
  );
  return (
    <div className="flow step-enter">
      <header className="flex flex-col gap-3">
        <h1 id={`${ids}-title`} className="page-title">
          {t('credits.title')}
        </h1>
        <p className="lead">{t('credits.intro')}</p>
      </header>
      <section aria-labelledby={`${ids}-sources`} className="flex flex-col gap-4">
        <h2 id={`${ids}-sources`} className="text-step-1 font-semibold text-navy">
          {t('credits.sources')}
        </h2>
        <ul className="flex flex-col gap-5">
          {sources.map((s) => (
            <li
              key={s.id}
              className="flex flex-col gap-1 border-t border-mist pt-4"
              lang="en"
              dir="ltr"
            >
              <p className="font-semibold text-navy">
                {s.url ? (
                  <a
                    href={s.url}
                    target="_blank"
                    rel="noopener noreferrer"
                    className="underline underline-offset-4"
                  >
                    {s.name}
                  </a>
                ) : (
                  s.name
                )}{' '}
                <span className="font-normal text-slate">({s.license})</span>
              </p>
              <p className="text-sm text-slate">{s.attribution}</p>
              {s.note ? <p className="text-sm text-slate">{s.note}</p> : null}
            </li>
          ))}
        </ul>
      </section>
      <section className="flex flex-col gap-2">
        <h2 className="text-step-1 font-semibold text-navy">{t('credits.ai.title')}</h2>
        <p className="text-base text-navy">{t('credits.ai.body')}</p>
      </section>
    </div>
  );
}
