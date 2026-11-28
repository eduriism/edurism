import { Link } from 'react-router';
import { useT } from '../i18n/useT';

export function NotFound() {
  const t = useT();
  return (
    <section className="space-y-4">
      <h1 className="text-2xl font-bold">{t('notFound.title')}</h1>
      <Link
        to="/"
        className="inline-flex min-h-11 items-center font-semibold text-primary underline"
      >
        {t('notFound.back')}
      </Link>
    </section>
  );
}
