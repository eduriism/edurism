import { useId } from 'react';
import { Link, useNavigate } from 'react-router';
import { RepairStep } from '../components/RepairStep';
import { useContent } from '../content/ContentProvider';
import type { Question } from '../content/types';
import { useI18n } from '../i18n/useT';
import { useSession } from '../state/session';
import {
  BTN_PRIMARY,
  BTN_SECONDARY,
  conceptName,
  languageBarrierLikely,
  languageName,
  repairLanguage,
} from './flow';

/** Repair path for the root concept: worked example + exercises per step, then retry. */
export function Repair() {
  const { t, lang: uiLang } = useI18n();
  const content = useContent();
  const session = useSession();
  const { state } = session;
  const navigate = useNavigate();
  const ids = useId();

  if (content.status === 'loading')
    return (
      <div className="flow">
        <p role="status">{t('content.loading')}</p>
      </div>
    );
  if (content.status === 'error')
    return (
      <div className="flow">
        <p role="alert">{t('content.error')}</p>
      </div>
    );

  const { index } = content;
  const d = state.diagnosis;
  if (!d) {
    return (
      <section className="flow">
        <p>{t('result.noDiagnosis')}</p>
        <Link to="/start" className={`${BTN_PRIMARY} self-start`}>
          {t('result.startLink')}
        </Link>
      </section>
    );
  }

  const thinkLang = state.thinkLang ?? state.classLang;
  const lang = repairLanguage(d, thinkLang, state.classLang);
  const langs = [lang, state.classLang, thinkLang, uiLang];
  const rootName = d.root ? conceptName(index, d.root, uiLang, ...langs).text : '';
  const repair = d.root ? index.repairs.get(d.root) : undefined;
  const showLanguageNote = languageBarrierLikely(d) && thinkLang !== state.classLang;

  const header = (
    <header className="flex flex-col gap-3">
      <h1 id={`${ids}-title`} className="page-title">
        {t('repair.title', { concept: rootName })}
      </h1>
      {showLanguageNote ? (
        <p className="flex flex-wrap items-center gap-4 rounded-2xl border-s-4 border-coral bg-white p-4 text-base text-navy">
          <span>{t('repair.languageNote', { language: languageName(lang, uiLang) })}</span>
          <Link to="/words" className={BTN_SECONDARY}>
            {t('repair.wordsLink')}
          </Link>
        </p>
      ) : null}
    </header>
  );

  if (!repair || repair.steps.length === 0) {
    return (
      <section aria-labelledby={`${ids}-title`} className="flow step-enter">
        {header}
        <p>{t('repair.noRepair', { concept: rootName })}</p>
        <Link to="/retry" className={`${BTN_PRIMARY} self-start`}>
          {t('repair.toRetry')}
        </Link>
      </section>
    );
  }

  const total = repair.steps.length;
  const stepIndex = Math.min(state.repairStep, total);
  const step = repair.steps[stepIndex];

  return (
    <section aria-labelledby={`${ids}-title`} className="flow step-enter">
      {header}
      {step ? (
        <RepairStep
          key={stepIndex}
          step={step}
          exercises={step.exercises
            .map((id) => index.questions.get(id))
            .filter((q): q is Question => q !== undefined)}
          stepNumber={stepIndex + 1}
          total={total}
          langs={langs}
          nextLabel={stepIndex + 1 < total ? t('repair.nextStep') : t('repair.toRetry')}
          onNext={() => {
            session.advanceRepair();
            if (stepIndex + 1 >= total) void navigate('/retry');
          }}
        />
      ) : (
        <div className="flex flex-col gap-4">
          <p role="status" className="text-lg text-navy">
            {t('repair.done')}
          </p>
          <Link to="/retry" className={`${BTN_PRIMARY} self-start`}>
            {t('repair.toRetry')}
          </Link>
        </div>
      )}
    </section>
  );
}

export default Repair;
