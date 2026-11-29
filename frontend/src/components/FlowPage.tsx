import type { ReactNode, Ref } from 'react';
import { JourneyTrail, type JourneyStage } from './JourneyTrail';

export interface FlowPageProps {
  /** Journey stage shown on the trail; omit on pages outside the journey. */
  stage?: JourneyStage;
  titleId?: string;
  /** Band heading (h1). Omitted only by loading/error states, which have no page title yet. */
  title?: ReactNode;
  /** Id of the element naming the section; defaults to `titleId`. */
  labelledBy?: string;
  lead?: ReactNode;
  /** Id for the lead paragraph, e.g. to describe a fieldset. */
  leadId?: string;
  headingRef?: Ref<HTMLHeadingElement>;
  /** Extra content inside the navy band, under the title and lead. */
  band?: ReactNode;
  /** Reading column (40rem) or wide (48rem), e.g. for the map. */
  width?: 'read' | 'wide';
  /** Smaller title and band, e.g. during the diagnosis. */
  compact?: boolean;
  /** Page body: cards lifted over the band's lower edge. */
  children?: ReactNode;
  testId?: string;
}

/** Three nodes, the last one found: echoes the landing trail. Decoration only. */
function BandTrail() {
  return (
    <svg
      viewBox="0 0 120 48"
      aria-hidden="true"
      focusable="false"
      className="absolute end-4 bottom-6 hidden h-12 w-30 opacity-40 sm:block rtl:-scale-x-100"
    >
      <path
        d="M8 38 C30 38 36 12 60 22 S92 10 108 12"
        fill="none"
        stroke="#F7FAFC"
        strokeWidth="2"
        strokeDasharray="4 5"
        strokeLinecap="round"
      />
      <circle cx="8" cy="38" r="4" fill="#F7FAFC" />
      <circle cx="60" cy="22" r="4" fill="#F7FAFC" />
      <circle cx="108" cy="12" r="7" fill="#DBFF00" />
      <circle cx="108" cy="12" r="2.6" fill="#102C40" />
    </svg>
  );
}

/**
 * One wrapper for every learner page: a navy band that continues the header (journey trail,
 * title, lead), then a body of white cards lifted over the band's edge.
 */
export function FlowPage({
  stage,
  titleId,
  title,
  labelledBy,
  lead,
  leadId,
  headingRef,
  band,
  width = 'read',
  compact = false,
  children,
  testId,
}: FlowPageProps) {
  const max = width === 'wide' ? 'max-w-[48rem]' : 'max-w-[40rem]';
  return (
    <section
      aria-labelledby={labelledBy ?? titleId}
      data-testid={testId}
      className="flex flex-1 flex-col"
    >
      <div className="band-map on-navy relative bg-navy text-cloud">
        <div
          className={`relative mx-auto ${max} px-5 pt-6 ${compact ? 'pb-16 sm:pt-8 sm:pb-20' : 'pb-20 sm:pt-10 sm:pb-24'}`}
        >
          {stage ? <JourneyTrail stage={stage} /> : null}
          {title !== undefined ? (
            <h1
              id={titleId}
              ref={headingRef}
              tabIndex={-1}
              className={`font-semibold tracking-[-0.02em] focus:outline-none ${compact ? 'text-step-1 sm:text-step-2' : 'text-step-3 leading-tight sm:text-step-4'}`}
            >
              {title}
            </h1>
          ) : null}
          {lead ? (
            <p id={leadId} className="mt-3 text-step-1 leading-relaxed text-navy-tint">
              {lead}
            </p>
          ) : null}
          {band ? (
            <div className={`${title !== undefined ? 'mt-5' : ''} flex flex-col gap-4`}>{band}</div>
          ) : null}
        </div>
        <BandTrail />
      </div>
      {children ? (
        <div
          className={`step-enter relative mx-auto -mt-14 flex w-full ${max} flex-col gap-6 px-4 pb-16 sm:px-5`}
        >
          {children}
        </div>
      ) : null}
    </section>
  );
}

export default FlowPage;
