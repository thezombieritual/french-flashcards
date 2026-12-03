import type { CardState, Language, Settings } from './types';

export interface QueueCard {
  id: string;
  deckId: string;
  language?: Language;
}

export function cardLanguage(card: { language?: Language }): Language {
  return card.language === 'zh' ? 'zh' : 'fr';
}

export function inStudyTrack(card: { deckId: string; language?: Language }, settings: Settings): boolean {
  if (settings.disabledDeckIds.includes(card.deckId)) return false;
  if (settings.study === 'both') return true;
  return cardLanguage(card) === settings.study;
}

export function buildSessionIds(
  cards: QueueCard[],
  states: Map<string, CardState>,
  settings: Settings,
  now: number,
  today: string,
): string[] {
  const enabled = cards.filter((card) => inStudyTrack(card, settings));
  const learning: { id: string; due: number }[] = [];
  const reviews: { id: string; due: number }[] = [];

  for (const card of enabled) {
    const state = states.get(card.id);
    if (!state || state.state === 'new' || state.due > now) continue;
    const bucket = state.state === 'learning' ? learning : reviews;
    bucket.push({ id: card.id, due: state.due });
  }
  learning.sort((a, b) => a.due - b.due);
  reviews.sort((a, b) => a.due - b.due);

  const languageOf = new Map(cards.map((card) => [card.id, cardLanguage(card)]));
  const introduced = (language: Language) =>
    [...states.values()].filter((state) => state.introducedOn === today && (languageOf.get(state.cardId) ?? 'fr') === language)
      .length;
  let frenchSlots = Math.max(0, settings.newPerDay - introduced('fr'));
  let chineseSlots = Math.max(0, settings.chineseNewPerDay - introduced('zh'));
  const fresh: string[] = [];
  for (const card of enabled) {
    const state = states.get(card.id);
    if (state && state.state !== 'new') continue;
    if (cardLanguage(card) === 'zh') {
      if (chineseSlots <= 0) continue;
      chineseSlots -= 1;
    } else {
      if (frenchSlots <= 0) continue;
      frenchSlots -= 1;
    }
    fresh.push(card.id);
  }

  return [...learning.map((item) => item.id), ...reviews.map((item) => item.id), ...fresh];
}
