import type { ReactNode } from 'react';
import { Link } from 'react-router';
import { DemoBadge } from '../demo/DemoBadge';
import { useT } from '../i18n/useT';

/** Where the concept map comes from (Learning Commons Knowledge Graph, Math Coherence Map). */
const GRAPH_CREDIT_URL =
  'https://docs.learningcommons.org/knowledge-graph/datasets/math-coherence-map';
/** The Knowledge Graph's `attributionStatement`, verbatim (a licence notice: kept in English). */
const KG_ATTRIBUTION =
  'Knowledge Graph is provided by Learning Commons under the CC BY-4.0 license. Learning Commons received learning progressions under CC0 from Student Achievement Partners. Common Core Mathematics standards provided by Common Good Learning Tools available at https://corestandards.org/wp-content/uploads/2023/09/Math_Standards1.pdf.';
/** The Common Core State Standards notice (kept in English). */
const CCSS_NOTICE =
  '© Copyright 2010. National Governors Association Center for Best Practices and Council of Chief State School Officers. All rights reserved.';

export function Layout({ children }: { children: ReactNode }) {
  const t = useT();
  return (
    <div className="flex min-h-dvh flex-col">
      <a
        href="#main"
        className="sr-only focus:not-sr-only focus:absolute focus:start-2 focus:top-2 focus:rounded focus:bg-surface-raised focus:px-3 focus:py-2"
      >
        {t('nav.skipToContent')}
      </a>
      <header className="border-b border-line bg-surface-raised">
        <div className="mx-auto flex max-w-3xl items-center px-4 py-3">
          <Link
            to="/"
            className="inline-flex min-h-11 items-center text-lg font-bold text-primary-strong"
          >
            {t('app.name')}
          </Link>
          <DemoBadge />
        </div>
      </header>
      <main id="main" className="mx-auto w-full max-w-3xl flex-1 px-4 py-8">
        {children}
      </main>
      <footer
        className="border-t border-line bg-surface-raised"
        aria-label={t('footer.heading')}
        data-testid="app-footer"
      >
        <div className="mx-auto flex max-w-3xl flex-col gap-1 px-4 py-3 text-xs text-ink-muted">
          <p>
            <a
              href={GRAPH_CREDIT_URL}
              target="_blank"
              rel="noopener noreferrer"
              className="underline underline-offset-2 hover:text-primary"
            >
              {t('footer.graphCredit')}
            </a>
          </p>
          <p lang="en" dir="ltr">
            {KG_ATTRIBUTION}
          </p>
          <p lang="en" dir="ltr">
            {CCSS_NOTICE}
          </p>
        </div>
      </footer>
    </div>
  );
}
