import { Link } from 'react-router';
import { useT } from '../i18n/useT';

export function NotFound() {
  const t = useT();
  return (
    <section className="flow">
      <h1 className="page-title">{t('notFound.title')}</h1>
      <Link to="/" className="btn-primary self-start">
        {t('notFound.back')}
      </Link>
    </section>
  );
}
