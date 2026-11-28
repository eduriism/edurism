import { lazy, Suspense } from 'react';
import { Route, Routes } from 'react-router';
import { useT } from './i18n/useT';
import { NotFound } from './screens/NotFound';

// Pages are lazy so each one is its own chunk and the build doesn't depend on all of them.
const Onboarding = lazy(() => import('./pages/Onboarding'));
const Exercise = lazy(() => import('./pages/Exercise'));
const Diagnosis = lazy(() => import('./pages/Diagnosis'));
const Reflect = lazy(() => import('./pages/Reflect'));
const Result = lazy(() => import('./pages/Result'));
const Repair = lazy(() => import('./pages/Repair'));
const Words = lazy(() => import('./pages/Words'));
const Retry = lazy(() => import('./pages/Retry'));
const Teacher = lazy(() => import('./pages/Teacher'));

function Loading() {
  const t = useT();
  return (
    <p role="status" className="text-ink-muted">
      {t('common.loading')}
    </p>
  );
}

/** All app routes. Rendered inside the app shell (`Layout`, which provides `<main>`). */
export function AppRoutes() {
  return (
    <Suspense fallback={<Loading />}>
      <Routes>
        <Route path="/" element={<Onboarding />} />
        <Route path="/exercise" element={<Exercise />} />
        <Route path="/diagnosis" element={<Diagnosis />} />
        <Route path="/reflect" element={<Reflect />} />
        <Route path="/result" element={<Result />} />
        <Route path="/repair" element={<Repair />} />
        <Route path="/words" element={<Words />} />
        <Route path="/retry" element={<Retry />} />
        <Route path="/teacher" element={<Teacher />} />
        <Route path="*" element={<NotFound />} />
      </Routes>
    </Suspense>
  );
}
