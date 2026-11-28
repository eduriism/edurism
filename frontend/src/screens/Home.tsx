import { useContent } from '../content/ContentProvider';
import { useT } from '../i18n/useT';

export function Home() {
  const t = useT();
  const content = useContent();

  return (
    <section aria-labelledby="home-title" className="space-y-6">
      <h1 id="home-title" className="text-3xl font-bold leading-tight sm:text-4xl">
        {t('app.tagline')}
      </h1>
      <p className="text-lg text-ink-muted">{t('home.intro')}</p>

      {content.status === 'loading' && (
        <p role="status" className="text-ink-muted">
          {t('content.loading')}
        </p>
      )}
      {content.status === 'error' && (
        <p role="alert" className="text-warn">
          {t('content.error')}
        </p>
      )}

      {/* Onboarding route arrives in F3/F4. */}
      <button
        type="button"
        disabled={content.status !== 'ready'}
        className="min-h-11 rounded-lg bg-primary px-6 py-3 font-semibold text-white hover:bg-primary-strong disabled:opacity-50"
      >
        {t('home.start')}
      </button>
    </section>
  );
}
