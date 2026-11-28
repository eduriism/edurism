import type { ReactNode } from 'react';
import { Link } from 'react-router';
import { DemoBadge } from '../demo/DemoBadge';
import { useT } from '../i18n/useT';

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
    </div>
  );
}
