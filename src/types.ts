export type Grade = 'again' | 'hard' | 'good' | 'easy';
export type CardStatus = 'new' | 'learning' | 'review';
export type Article = 'le' | 'la' | "l'" | 'les' | 'un' | 'une';
export type Language = 'fr' | 'zh';
export type StudyTrack = 'fr' | 'zh' | 'both';

export interface Card {
  id: string;
  deckId: string;
  language: Language;
  topic: string;
  /** French headword, or the simplified character on a Chinese card. */
  french: string;
  article: Article | null;
  english: string;
  example: string;
  exampleEn: string;
  icon: string;
  note?: string;
  photo?: string;
  photoCredit?: string;
  audio?: string;
  audioExample?: string;
  audioSource?: string;
  audioCredit?: string;
  traditional?: string;
  pinyin?: string;
  strokes?: number;
  radical?: string;
  hook?: string;
  strokeOrderUrl?: string;
}

export interface Deck {
  id: string;
  name: string;
  description: string;
  level: string;
  language: Language;
  cards: Card[];
}

export interface PlannedDeck {
  id: string;
  name: string;
  level: string;
  blurb: string;
}

export interface CardState {
  cardId: string;
  ease: number;
  intervalDays: number;
  repetitions: number;
  due: number;
  lapses: number;
  lastReview: number | null;
  updatedAt: number;
  state: CardStatus;
  learningStep: number;
  introducedOn: string | null;
}

export interface ReviewLog {
  id: string;
  cardId: string;
  grade: Grade;
  reviewedAt: number;
  synced?: boolean;
}

export interface Settings {
  newPerDay: number;
  /** New Chinese cards per day. Kept on this device so it does not need a database column. */
  chineseNewPerDay: number;
  /** Which language track Study uses. Also stored only on this device. */
  study: StudyTrack;
  autoplay: boolean;
  disabledDeckIds: string[];
  updatedAt: number;
}

export interface DirtySet {
  cardIds: string[];
  reviewIds: string[];
  settings: boolean;
}
