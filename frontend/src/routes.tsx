import { lazy, Suspense } from 'react';
import { Route, Routes } from 'react-router';
import { useT } from './i18n/useT';
import { NotFound } from './screens/NotFound';

// Pages are lazy so each one is its own chunk and the build doesn't depend on all of them.
const Landing = lazy(() => import('./pages/Landing'));
const Start = lazy(() => import('./pages/Start'));
const Exercise = lazy(() => import('./pages/Exercise'));
const Diagnosis = lazy(() => import('./pages/Diagnosis'));
const Reflect = lazy(() => import('./pages/Reflect'));
const Result = lazy(() => import('./pages/Result'));
const Repair = lazy(() => import('./pages/Repair'));
const Words = lazy(() => import('./pages/Words'));
const Retry = lazy(() => import('./pages/Retry'));
const Teacher = lazy(() => import('./pages/Teacher'));
const Credits = lazy(() => import('./pages/Credits'));

function Loading() {
  const t = useT();
  return (
    <div className="flow">
      <p role="status" className="text-slate">
        {t('common.loading')}
      </p>
    </div>
  );
}

/** All app routes. Rendered inside the app shell (`Layout`, which provides `<main>`). */
export function AppRoutes() {
  return (
    <Suspense fallback={<Loading />}>
      <Routes>
        <Route path="/" element={<Landing />} />
        <Route path="/start" element={<Start />} />
        <Route path="/exercise" element={<Exercise />} />
        <Route path="/diagnosis" element={<Diagnosis />} />
        <Route path="/reflect" element={<Reflect />} />
        <Route path="/result" element={<Result />} />
        <Route path="/repair" element={<Repair />} />
        <Route path="/words" element={<Words />} />
        <Route path="/retry" element={<Retry />} />
        <Route path="/teacher" element={<Teacher />} />
        <Route path="/credits" element={<Credits />} />
        <Route path="*" element={<NotFound />} />
      </Routes>
    </Suspense>
  );
}
