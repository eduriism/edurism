import { useId } from 'react';
import { Link } from 'react-router';
import { TrailMap } from '../components/brand/TrailMap';
import { AnswerPicture, DescribePicture, LearnPicture } from '../components/landing/StepPictures';
import { translate, type MessageKey } from '../i18n/translate';

/**
 * The landing page is always in English, whatever the browser language: learners pick their
 * languages on /start, and every screen after that follows their choice.
 */
function t(key: MessageKey, params?: Record<string, string | number>): string {
  return translate('en', key, params);
}

/** The landing page: what Edurism does, in a few lines, and one way in. */
export function Landing() {
  const ids = useId();

  return (
    <div lang="en" dir="ltr">
      <section
        aria-labelledby={`${ids}-title`}
        // Fills the first screen below the header, whatever its height.
        className="flex min-h-[calc(100svh-var(--header-h))] items-center bg-navy text-cloud"
      >
        <div className="mx-auto grid w-full max-w-6xl items-center gap-10 px-5 py-[clamp(1.5rem,5svh,3rem)] lg:grid-cols-[minmax(0,1.2fr)_minmax(0,1fr)] lg:gap-8">
          <div className="flex max-w-[36rem] flex-col gap-6">
            <h1
              id={`${ids}-title`}
              className="text-step-4 leading-[1.06] font-semibold tracking-[-0.03em] sm:text-step-5 lg:text-[3.5rem]"
            >
              <span className="block">{t('landing.title.line1')}</span>
              <span className="block text-lime">{t('landing.title.line2')}</span>
            </h1>
            <p className="max-w-[30rem] text-step-1 leading-relaxed text-navy-tint">
              {t('landing.intro')}
            </p>
            <div className="flex flex-wrap items-center gap-x-6 gap-y-3 pt-2">
              <Link to="/start" className="btn-lime min-h-14 px-10 text-lg">
                {t('landing.start')}
              </Link>
              <p className="text-base text-navy-tint">{t('landing.privacy')}</p>
            </div>
          </div>

          <TrailMap
            // Sized from the viewport height, so the hero fits the first screen on any display.
            className="mx-auto h-[clamp(20rem,58svh,36rem)] w-full max-w-md"
            labels={{
              failedCaption: t('landing.map.failed'),
              found: t('landing.map.found'),
              top: t('landing.map.top'),
              second: t('landing.map.second'),
              third: t('landing.map.third'),
              gap: t('landing.map.gap'),
              description: t('landing.map.description'),
            }}
          />
        </div>
      </section>

      <HowItWorks />

      <footer className="flex-1 border-t border-mist bg-cloud">
        <div className="mx-auto flex max-w-6xl flex-wrap items-center justify-between gap-4 px-5 py-8">
          <p className="text-base text-slate">{t('landing.tutors.body')}</p>
          <Link to="/teacher" className="btn-secondary">
            {t('landing.tutors.link')}
          </Link>
        </div>
      </footer>
    </div>
  );
}

const STEPS = [
  { title: 'landing.how.1.title', body: 'landing.how.1.body', Picture: DescribePicture },
  { title: 'landing.how.2.title', body: 'landing.how.2.body', Picture: AnswerPicture },
  { title: 'landing.how.3.title', body: 'landing.how.3.body', Picture: LearnPicture },
] as const;

/** The three steps of a session. */
function HowItWorks() {
  const ids = useId();

  return (
    <section aria-labelledby={`${ids}-how`} className="bg-cloud text-navy">
      <div className="mx-auto max-w-6xl px-5 py-16 sm:py-20">
        <div className="flex flex-col gap-8">
          <h2 id={`${ids}-how`} className="text-step-3 leading-tight font-semibold">
            {t('landing.how.title')}
          </h2>
          {/* A real sequence, so it's numbered. */}
          <ol className="grid gap-10 md:grid-cols-3 md:gap-6">
            {STEPS.map(({ title, body, Picture }, i) => (
              <li key={title} className="flex flex-col gap-5">
                <Picture />
                <div className="flex flex-col gap-1.5 px-1">
                  <h3 className="flex items-baseline gap-3 text-step-1 font-semibold">
                    <span aria-hidden="true" className="text-slate tabular-nums">
                      {i + 1}
                    </span>
                    {t(title)}
                  </h3>
                  <p className="text-base leading-relaxed text-slate">{t(body)}</p>
                </div>
              </li>
            ))}
          </ol>
        </div>
      </div>
    </section>
  );
}

export default Landing;
