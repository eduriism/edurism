import type { ReactNode } from 'react';
import { Link, useLocation } from 'react-router';
import { DemoBadge } from '../demo/DemoBadge';
import { useT } from '../i18n/useT';
import { Wordmark } from './brand/Sprout';

/**
 * App shell. The landing page (`/`) sits on navy and lays itself out full-width;
 * every other screen is a calm light page and sets its own reading column.
 */
export function Layout({ children }: { children: ReactNode }) {
  const t = useT();
  const { pathname } = useLocation();
  const landing = pathname === '/';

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
        tabIndex={-1}
        className={`flex w-full flex-1 flex-col focus:outline-none ${landing ? 'on-navy' : ''}`}
      >
        {children}
      </main>
    </div>
  );
}
