import { useEffect, useRef, type ReactNode } from 'react';
import { Link, useLocation } from 'react-router';
import { DemoBadge } from '../demo/DemoBadge';
import { useT } from '../i18n/useT';
import { Wordmark } from './brand/Sprout';

/** Where the concept map comes from (Learning Commons Knowledge Graph, Math Coherence Map). */
const GRAPH_CREDIT_URL =
  'https://docs.learningcommons.org/knowledge-graph/datasets/math-coherence-map';
/**
 * The Knowledge Graph's `attributionStatement`s, verbatim (content/SOURCES.md). Licence notices
 * stay in English.
 */
const KG_ATTRIBUTION =
  'Knowledge Graph is provided by Learning Commons under the CC BY-4.0 license. Learning Commons received learning progressions under CC0 from Student Achievement Partners. Common Core Mathematics standards provided by Common Good Learning Tools available at https://corestandards.org/wp-content/uploads/2023/09/Math_Standards1.pdf.';
/** The Common Core State Standards notice (content/SOURCES.md). */
const CCSS_NOTICE =
  'Common Core State Standards © NGA Center and CCSSO (National Governors Association Center for Best Practices and Council of Chief State School Officers).';

/** Credits on every page: the concept map's source and the standards notice. */
function CreditsFooter() {
  const t = useT();
  return (
    <footer
      aria-label={t('footer.heading')}
      data-testid="app-footer"
      className="border-t border-mist bg-cloud"
    >
      <div className="mx-auto flex max-w-6xl flex-col gap-2 px-5 py-6 text-sm leading-relaxed text-slate">
        <p>
          <a
            href={GRAPH_CREDIT_URL}
            target="_blank"
            rel="noopener noreferrer"
            className="underline underline-offset-4"
          >
            {t('footer.graphCredit')}
          </a>
          {' · '}
          {t('footer.itemCredit')}
        </p>
        <p lang="en" dir="ltr" className="break-words">
          {KG_ATTRIBUTION}
        </p>
        <p lang="en" dir="ltr">
          {CCSS_NOTICE}
        </p>
      </div>
    </footer>
  );
}

/**
 * App shell. The landing page (`/`) sits on navy and lays itself out full-width;
 * every other screen is a calm light page and sets its own reading column.
 */
export function Layout({ children }: { children: ReactNode }) {
  const t = useT();
  const { pathname } = useLocation();
  const landing = pathname === '/';
  const mainRef = useRef<HTMLElement>(null);
  const firstPath = useRef(pathname);

  // On every route change, move focus to the new page so keyboard and screen-reader users start
  // at its top. A page that already focused something inside <main> (e.g. its heading) keeps it.
  useEffect(() => {
    if (firstPath.current === pathname) return;
    firstPath.current = '';
    const main = mainRef.current;
    if (!main) return;
    const active = document.activeElement;
    if (active && active !== document.body && main.contains(active)) return;
    main.focus();
  }, [pathname]);

  return (
    <div className={`flex min-h-dvh flex-col ${landing ? 'bg-navy' : ''}`}>
      <a
        href="#main"
        className="sr-only focus:not-sr-only focus:absolute focus:start-3 focus:top-3 focus:z-50 focus:rounded-full focus:bg-lime focus:px-4 focus:py-2 focus:text-navy"
      >
        {t('nav.skipToContent')}
      </a>
      <header className={landing ? 'on-navy' : 'border-b border-mist bg-cloud/90'}>
        <div className="mx-auto flex h-(--header-h) max-w-6xl items-center gap-4 px-5">
          <Link
            to="/"
            aria-label={t('app.name')}
            className="inline-flex min-h-11 items-center rounded-lg"
          >
            <Wordmark tone={landing ? 'dark' : 'light'} />
          </Link>
          <DemoBadge onNavy={landing} />
        </div>
      </header>
      <main
        id="main"
        ref={mainRef}
        tabIndex={-1}
        className={`flex w-full flex-1 flex-col focus:outline-none ${landing ? 'on-navy' : ''}`}
      >
        {children}
      </main>
      <CreditsFooter />
    </div>
  );
}
