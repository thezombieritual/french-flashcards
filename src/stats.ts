import { dayKey, streakFromDays } from './dates';
import { cardLanguage, inStudyTrack } from './queue';
import type { Card, CardState, ReviewLog, Settings } from './types';

export interface Summary {
  due: number;
  newLeft: number;
  frenchNewLeft: number;
  chineseNewLeft: number;
  streak: number;
  learned: number;
  accuracy: number | null;
  reviewsToday: number;
  tricky: number;
}

export function summarize(
  cards: Card[],
  states: Map<string, CardState>,
  reviews: ReviewLog[],
  settings: Settings,
  now: number,
  today: string,
): Summary {
  const visible = cards.filter((card) => inStudyTrack(card, settings));
  const visibleIds = new Set(visible.map((card) => card.id));
  const languageOf = new Map(cards.map((card) => [card.id, cardLanguage(card)]));
  let due = 0;
  let learned = 0;
  let tricky = 0;
  for (const state of states.values()) {
    if (!visibleIds.has(state.cardId)) continue;
    if (state.state !== 'new' && state.due <= now) due += 1;
    if (state.state === 'review' && state.intervalDays >= 1) learned += 1;
    if (state.lapses > 0) tricky += 1;
  }
  const introduced = (language: 'fr' | 'zh') =>
    [...states.values()].filter(
      (state) => state.introducedOn === today && (languageOf.get(state.cardId) ?? 'fr') === language,
    ).length;
  const frenchNewLeft = Math.max(0, settings.newPerDay - introduced('fr'));
  const chineseNewLeft = Math.max(0, settings.chineseNewPerDay - introduced('zh'));
  const remembered = reviews.filter((review) => review.grade === 'good' || review.grade === 'easy').length;
  return {
    due,
    newLeft: settings.study === 'zh' ? chineseNewLeft : frenchNewLeft,
    frenchNewLeft,
    chineseNewLeft,
    streak: streakFromDays(
      reviews.map((review) => dayKey(review.reviewedAt)),
      today,
    ),
    learned,
    accuracy: reviews.length ? remembered / reviews.length : null,
    reviewsToday: reviews.filter((review) => dayKey(review.reviewedAt) === today).length,
    tricky,
  };
}
