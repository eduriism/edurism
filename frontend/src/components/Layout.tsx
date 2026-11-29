import { useEffect, useRef, type ReactNode } from 'react';
import { Link, useLocation } from 'react-router';
import { DemoBadge } from '../demo/DemoBadge';
import { useT } from '../i18n/useT';
import { Wordmark } from './brand/Sprout';

/** One quiet line on every page; every licence notice lives on /credits. */
function CreditsFooter() {
  const t = useT();
  return (
    <footer
      aria-label={t('footer.heading')}
      data-testid="app-footer"
      className="border-t border-mist bg-cloud"
    >
      <div className="mx-auto flex max-w-6xl flex-wrap gap-x-4 gap-y-1 px-5 py-4 text-sm text-slate">
        <Link to="/credits" className="underline underline-offset-4 hover:text-navy">
          {t('footer.credits')}
        </Link>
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
  // Every learner screen opens on a navy band, so the header stays navy and joins it.
  // Only the teacher view keeps the light header.
  const navyHeader = pathname !== '/teacher';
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
    <div className={`flex min-h-dvh flex-col ${landing ? 'bg-navy' : 'bg-cloud bg-map'}`}>
      <a
        href="#main"
        className="sr-only focus:not-sr-only focus:absolute focus:start-3 focus:top-3 focus:z-50 focus:rounded-full focus:bg-lime focus:px-4 focus:py-2 focus:text-navy"
      >
        {t('nav.skipToContent')}
      </a>
      <header className={navyHeader ? 'on-navy bg-navy' : 'border-b border-mist bg-cloud/90'}>
        <div className="mx-auto flex h-(--header-h) max-w-6xl items-center gap-4 px-5">
          <Link
            to="/"
            aria-label={t('app.name')}
            className="inline-flex min-h-11 items-center rounded-lg"
          >
            <Wordmark tone={navyHeader ? 'dark' : 'light'} />
          </Link>
          <DemoBadge onNavy={navyHeader} />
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
