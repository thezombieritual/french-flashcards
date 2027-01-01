import type { Card } from './types';

export function escapeHtml(value: string): string {
  return value
    .replaceAll('&', '&amp;')
    .replaceAll('<', '&lt;')
    .replaceAll('>', '&gt;')
    .replaceAll('"', '&quot;')
    .replaceAll("'", '&#39;');
}

export function formatFrench(card: Pick<Card, 'article' | 'french'>): string {
  if (!card.article) return card.french;
  if (card.article.endsWith("'")) return `${card.article}${card.french}`;
  return `${card.article} ${card.french}`;
}

export function promptText(card: Pick<Card, 'article' | 'french' | 'language'>): string {
  if (card.language === 'zh') return card.french;
  return formatFrench(card);
}

const TOPIC_LABELS: Record<string, string> = {
  greetings: 'Greetings',
  people: 'People',
  family: 'Family',
  home: 'Home',
  food: 'Food',
  numbers: 'Numbers',
  days: 'Days',
  time: 'Time',
  verbs: 'Verbs',
  phrases: 'Phrases',
  market: 'Market',
  table: 'Table',
  ordering: 'Ordering',
  rooms: 'Rooms',
  cleaning: 'Cleaning',
  things: 'Things',
  weather: 'Weather',
  months: 'Months',
  seasons: 'Seasons',
  clock: 'Clock',
  frequency: 'Frequency',
  station: 'Station',
  way: 'Finding the way',
  trip: 'Trip',
  strokes: 'Strokes',
  radicals: 'Radicals',
  hsk1: 'HSK 1',
  body: 'Body',
  symptoms: 'Symptoms',
  care: 'Care',
  appointments: 'Appointments',
  emergencies: 'Emergencies',
  jobs: 'Jobs',
  office: 'Office',
  contracts: 'Contracts',
  meetings: 'Meetings',
  phone: 'Phone and email',
  republic: 'Republic',
  institutions: 'Institutions',
  mairie: 'Mairie',
  voting: 'Voting',
  rights: 'Rights and duties',
  paperwork: 'Paperwork',
  symbols: 'Symbols',
};

export function topicLabel(topic: string): string {
  return TOPIC_LABELS[topic] ?? topic;
}

export function iconUrl(icon: string): string {
  return `${import.meta.env.BASE_URL}icons/${icon}`;
}

export function assetUrl(path: string): string {
  return `${import.meta.env.BASE_URL}${path.replace(/^\//, '')}`;
}

export function hasPhoto(card: Pick<Card, 'language' | 'photo'>): boolean {
  return card.language === 'fr' && Boolean(card.photo);
}

export function greeting(now: Date): string {
  const hour = now.getHours();
  if (hour >= 5 && hour < 18) return 'Bonjour';
  return 'Bonsoir';
}
