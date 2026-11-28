// Search aliases for the covered topics (the entries), from the v2 build contract, section 5.
// Hand-written keyword lists in the prepared UI languages (en/de/tr/es). They are only used to
// match what a learner types against the topics we cover: plain keyword/fuzzy matching in the
// browser, no AI. Entries without a record here are still found by their text and concept names.

export interface TopicSynonyms {
  /** Entry id from content.json. */
  entryId: string;
  /** Concept ids whose entries share these aliases (e.g. a fallback target standard). */
  concepts: readonly string[];
  /** Short topic title per UI language; falls back to the entry concept's name. */
  title: Readonly<Partial<Record<string, string>>>;
  /** Search aliases per language. */
  aliases: Readonly<Partial<Record<string, readonly string[]>>>;
}

export const TOPIC_SYNONYMS: readonly TopicSynonyms[] = [
  {
    entryId: 'entry_cond_prob',
    concepts: ['ccss_hss_cp_a_3', 'ccss_hss_cp_b_6'],
    title: {
      en: 'Conditional probability',
      de: 'Bedingte Wahrscheinlichkeit',
      tr: 'Koşullu olasılık',
      es: 'Probabilidad condicional',
    },
    aliases: {
      en: [
        'conditional probability',
        'P(A given B)',
        'P(A|B)',
        'probability given',
        'two-way table',
        'dependent events',
        'independent events',
        'probability',
        'chance',
      ],
      de: [
        'bedingte Wahrscheinlichkeit',
        'Wahrscheinlichkeit',
        'Vierfeldertafel',
        'abhängige Ereignisse',
        'unabhängige Ereignisse',
        'unter der Bedingung',
        'Stochastik',
      ],
      tr: [
        'koşullu olasılık',
        'olasılık',
        'iki yönlü tablo',
        'bağımlı olaylar',
        'bağımsız olaylar',
        'ihtimal',
      ],
      es: [
        'probabilidad condicional',
        'probabilidad',
        'tabla de doble entrada',
        'tabla de contingencia',
        'sucesos dependientes',
        'eventos dependientes',
        'sucesos independientes',
      ],
    },
  },
  {
    entryId: 'entry_linear_eq',
    concepts: ['ccss_8_ee_c_7_b'],
    title: {
      en: 'Solving linear equations',
      de: 'Lineare Gleichungen lösen',
      tr: 'Doğrusal denklem çözme',
      es: 'Resolver ecuaciones lineales',
    },
    aliases: {
      en: [
        'linear equation',
        'solve for x',
        'equation',
        'unknown',
        'rearrange',
        'balance',
        'algebra',
      ],
      de: [
        'lineare Gleichung',
        'Gleichung',
        'Gleichungen lösen',
        'nach x auflösen',
        'Unbekannte',
        'umstellen',
        'umformen',
        'Waage',
        'Algebra',
      ],
      tr: [
        'doğrusal denklem',
        'birinci dereceden denklem',
        'denklem',
        'denklem çözme',
        'bilinmeyen',
        'cebir',
      ],
      es: [
        'ecuación lineal',
        'ecuación',
        'resolver ecuaciones',
        'despejar x',
        'incógnita',
        'despejar',
        'álgebra',
      ],
    },
  },
  {
    entryId: 'entry_area_rect',
    concepts: ['ccss_3_md_c_7_b'],
    title: {
      en: 'Area of rectangles (word problems)',
      de: 'Flächeninhalt von Rechtecken (Textaufgaben)',
      tr: 'Dikdörtgenin alanı (sözel problemler)',
      es: 'Área de rectángulos (problemas)',
    },
    aliases: {
      en: [
        'area',
        'rectangle',
        'length times width',
        'square metres',
        'square meters',
        'garden',
        'floor',
        'room',
      ],
      de: [
        'Flächeninhalt',
        'Fläche',
        'Rechteck',
        'Länge mal Breite',
        'Quadratmeter',
        'Garten',
        'Fußboden',
        'Boden',
        'Zimmer',
      ],
      tr: ['alan', 'dikdörtgen', 'uzunluk çarpı genişlik', 'metrekare', 'bahçe', 'zemin', 'oda'],
      es: [
        'área',
        'rectángulo',
        'largo por ancho',
        'metros cuadrados',
        'jardín',
        'suelo',
        'piso',
        'habitación',
      ],
    },
  },
];

/** The synonyms record for an entry: by entry id first, then by its concept. */
export function synonymsFor(
  entry: { id: string; concept: string },
  records: readonly TopicSynonyms[] = TOPIC_SYNONYMS,
): TopicSynonyms | undefined {
  return (
    records.find((r) => r.entryId === entry.id) ??
    records.find((r) => r.concepts.includes(entry.concept))
  );
}
