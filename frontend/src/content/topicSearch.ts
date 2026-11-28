// "What do you find hard in maths?": matches the learner's own words against the covered topics
// (the entries). Plain keyword and fuzzy matching in the browser, no AI and no network.
//
// Each entry is described by its topic title and aliases (`content.topics`, plus the extra
// fallback list in topicSynonyms.ts), the names of its concept in every prepared language, and
// its problem text. A query matches an entry when its
// meaningful words (stop words removed) are found there, on average with weight >= MATCH_SCORE.
// Problem text counts less than names and aliases, so one stray word in a problem never makes
// an unrelated topic look covered.
import type { Content, Entry, LocalizedText } from './types';
import { synonymsFor, TOPIC_SYNONYMS, type TopicSynonyms } from './topicSynonyms';

/** Title and aliases of an entry's topic: `content.topics` first, topicSynonyms.ts as fallback. */
export interface TopicInfo {
  title: LocalizedText;
  aliases: Partial<Record<string, readonly string[]>>;
}

export function topicInfo(
  content: Content,
  entry: Entry,
  synonyms: readonly TopicSynonyms[] = TOPIC_SYNONYMS,
): TopicInfo {
  const fromContent = content.topics?.find((t) => t.entry_id === entry.id);
  const fallback = synonymsFor(entry, synonyms);
  const aliases: Record<string, string[]> = {};
  for (const source of [fromContent?.aliases, fallback?.aliases]) {
    for (const [lang, list] of Object.entries(source ?? {})) {
      aliases[lang] = [...(aliases[lang] ?? []), ...(list ?? [])];
    }
  }
  return { title: { ...fallback?.title, ...fromContent?.title }, aliases };
}

/** Covered topics in display order: the order of `content.topics`, then any other entries. */
export function coveredEntries(content: Content): Entry[] {
  const order = new Map((content.topics ?? []).map((t, i) => [t.entry_id, i]));
  return content.entries
    .map((entry, i) => ({ entry, i }))
    .sort(
      (a, b) =>
        (order.get(a.entry.id) ?? Infinity) - (order.get(b.entry.id) ?? Infinity) || a.i - b.i,
    )
    .map(({ entry }) => entry);
}

export const MATCH_SCORE = 0.5;
const WEIGHT_ALIAS = 1;
const WEIGHT_NAME = 0.8;
const WEIGHT_TEXT = 0.4;
/** Factor for an approximate (prefix/typo) word match. */
const FUZZY = 0.9;

/** Words that say nothing about the topic, in the prepared languages (already normalized). */
const STOP_WORDS = new Set(
  [
    // en
    'i im me my a an the of to in on at for with and or is are am be it its this that how what',
    'why do does don dont not can cant get find hard difficult really very so help understand',
    'struggle about all maths math mathematics problem problems exercise exercises task tasks',
    'school class',
    // de
    'ich du mir mich der die das den dem des ein eine einen einem einer und oder mit von zu zum',
    'zur bei im ist sind wie was warum finde schwer schwierig verstehe nicht kein keine sehr',
    'mathe mathematik aufgabe aufgaben hilfe immer auch',
    // tr
    'ben bana beni bir ve veya ile bu su ne nasil neden cok zor anlamiyorum matematik soru',
    'sorular icin de da mi',
    // es
    'yo mi el la los las lo del un una unos unas y o con en es son como que por para dificil',
    'dificiles entiendo no muy matematicas mates problema problemas ejercicio ejercicios ayuda',
  ]
    .join(' ')
    .split(' '),
);

/** Lowercase, no accents, LaTeX commands and punctuation turned into spaces. */
export function normalize(text: string): string {
  return text
    .replace(/\\[a-zA-Z]+/g, ' ')
    .toLowerCase()
    .replace(/ı/g, 'i')
    .replace(/ß/g, 'ss')
    .normalize('NFD')
    .replace(/\p{M}/gu, '')
    .replace(/[^\p{L}\p{N}]+/gu, ' ')
    .trim();
}

function words(text: string): string[] {
  return normalize(text).split(' ').filter(Boolean);
}

function editDistance(a: string, b: string, max: number): number {
  if (Math.abs(a.length - b.length) > max) return max + 1;
  let prev = Array.from({ length: b.length + 1 }, (_, j) => j);
  for (let i = 1; i <= a.length; i++) {
    const cur = [i];
    for (let j = 1; j <= b.length; j++) {
      const cost = a[i - 1] === b[j - 1] ? 0 : 1;
      cur[j] = Math.min((prev[j] ?? 0) + 1, (cur[j - 1] ?? 0) + 1, (prev[j - 1] ?? 0) + cost);
    }
    prev = cur;
  }
  return prev[b.length] ?? max + 1;
}

/** 1 for the same word, FUZZY for a close one (shared stem, compound, small typo), else 0. */
export function wordMatch(query: string, word: string): number {
  if (query === word) return 1;
  const short = Math.min(query.length, word.length);
  if (short < 4) return 0;
  let prefix = 0;
  while (prefix < short && query[prefix] === word[prefix]) prefix++;
  // Same stem: "equations"/"equation", "solving"/"solve", "gleichungen"/"gleichung".
  if (prefix >= 4 && prefix >= 0.75 * short) return FUZZY;
  // Compounds: "wahrscheinlichkeitsrechnung" contains "wahrscheinlichkeit".
  if (short >= 6 && (query.includes(word) || word.includes(query))) return FUZZY;
  // Typos: one edit for 5-7 letters, two from 8 letters.
  const allowed = short >= 8 ? 2 : short >= 5 ? 1 : 0;
  if (allowed > 0 && editDistance(query, word, allowed) <= allowed) return FUZZY;
  return 0;
}

interface Field {
  /** Normalized phrase, e.g. "conditional probability". */
  phrase: string;
  words: string[];
  weight: number;
}

export interface TopicMatch {
  entry: Entry;
  score: number;
}

function fieldsFor(content: Content, entry: Entry, topic: TopicInfo): Field[] {
  const fields: Field[] = [];
  const add = (text: string | undefined, weight: number) => {
    if (!text) return;
    const phrase = normalize(text);
    if (phrase !== '') fields.push({ phrase, words: phrase.split(' '), weight });
  };
  for (const list of Object.values(topic.aliases)) {
    for (const alias of list ?? []) add(alias, WEIGHT_ALIAS);
  }
  for (const title of Object.values(topic.title)) add(title, WEIGHT_ALIAS);
  const concept = content.concepts.find((c) => c.id === entry.concept);
  for (const name of Object.values(concept?.name ?? {})) add(name, WEIGHT_NAME);
  for (const text of Object.values(entry.text)) add(text, WEIGHT_TEXT);
  return fields;
}

/** Whole-word containment: " a b " inside " x a b y ". */
const containsPhrase = (haystack: string, needle: string) =>
  ` ${haystack} `.includes(` ${needle} `);

/** How well `query` fits the entry, 0..1. */
function scoreEntry(query: string, fields: readonly Field[]): number {
  const phrase = normalize(query);
  if (phrase === '') return 0;
  let best = 0;
  // Whole phrases: the query inside an alias/name ("given b" in "p a given b"),
  // or an alias/name inside the query ("i struggle with conditional probability").
  for (const f of fields) {
    if (f.weight < WEIGHT_NAME) continue;
    if (phrase.length >= 3 && containsPhrase(f.phrase, phrase)) best = Math.max(best, f.weight);
    if (f.phrase.length >= 4 && containsPhrase(phrase, f.phrase)) best = Math.max(best, f.weight);
  }
  const meaningful = phrase.split(' ').filter((w) => w.length >= 2 && !STOP_WORDS.has(w));
  if (meaningful.length > 0) {
    let sum = 0;
    for (const q of meaningful) {
      let wordBest = 0;
      for (const f of fields) {
        for (const w of f.words) wordBest = Math.max(wordBest, f.weight * wordMatch(q, w));
      }
      sum += wordBest;
    }
    best = Math.max(best, sum / meaningful.length);
  }
  return best;
}

/** True if the query has any word that could name a topic (not only stop words or symbols). */
export function isMeaningfulQuery(query: string): boolean {
  return words(query).some((w) => w.length >= 2 && !STOP_WORDS.has(w));
}

/**
 * Entries that match `query`, best first (ties keep content order). Empty when nothing matches:
 * then the topic is not covered.
 */
export function searchTopics(
  content: Content,
  query: string,
  synonyms: readonly TopicSynonyms[] = TOPIC_SYNONYMS,
): TopicMatch[] {
  return coveredEntries(content)
    .map((entry, order) => ({
      entry,
      order,
      score: scoreEntry(query, fieldsFor(content, entry, topicInfo(content, entry, synonyms))),
    }))
    .filter((m) => m.score >= MATCH_SCORE)
    .sort((a, b) => b.score - a.score || a.order - b.order)
    .map(({ entry, score }) => ({ entry, score }));
}
