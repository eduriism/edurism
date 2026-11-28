// General topics for the floating concept view. The content contract has no topic field
// (docs/DECISIONS.md "Data contract"), so the grouping lives here. A concept that isn't
// listed falls into "other". Topic names are translated: i18n key `topic.<id>`.

export const TOPICS = [
  'numbers',
  'fractions',
  'geometry',
  'algebra',
  'functions',
  'derivatives',
  'other',
] as const;

export type Topic = (typeof TOPICS)[number];

const BY_CONCEPT: Partial<Record<string, Topic>> = {
  int_mul: 'numbers',
  neg_numbers: 'numbers',
  order_ops: 'numbers',
  powers: 'numbers',
  frac_concept: 'fractions',
  frac_equiv: 'fractions',
  frac_add: 'fractions',
  frac_mul: 'fractions',
  frac_div: 'fractions',
  area_rect: 'geometry',
  area_rect_word: 'geometry',
  var_expr: 'algebra',
  lin_eq: 'algebra',
  alg_frac: 'algebra',
  func_concept: 'functions',
  func_linear: 'functions',
  deriv_concept: 'derivatives',
  deriv_power: 'derivatives',
  deriv_sum: 'derivatives',
  deriv_product: 'derivatives',
  deriv_quotient: 'derivatives',
};

export function topicOf(conceptId: string): Topic {
  return BY_CONCEPT[conceptId] ?? 'other';
}
