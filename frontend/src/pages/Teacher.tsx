import { useT } from '../i18n/useT';

// Placeholder: the simulated class view (sample data only) arrives in F7.
export default function Teacher() {
  const t = useT();
  return (
    <section aria-labelledby="teacher-title" className="space-y-4">
      <h1 id="teacher-title" className="text-2xl font-bold">
        {t('teacher.title')}
      </h1>
      <p className="text-ink-muted">{t('teacher.comingSoon')}</p>
    </section>
  );
}
