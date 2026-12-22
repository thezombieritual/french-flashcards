import type { Card } from './types';
import { speakCard, speakText, speechLang, stopSpeech } from './speech';
import { promptText } from './text';

let current: HTMLAudioElement | null = null;
const cache = new Map<string, HTMLAudioElement>();

export function bundledAudioUrl(path: string): string {
  return `${import.meta.env.BASE_URL}${path.replace(/^\//, '')}`;
}

function preparedAudio(url: string): HTMLAudioElement {
  const existing = cache.get(url);
  if (existing) return existing;
  const audio = new Audio();
  audio.setAttribute('playsinline', 'true');
  audio.preload = 'auto';
  audio.src = url;
  audio.load();
  cache.set(url, audio);
  return audio;
}

/** Fetch the current card's word and example MP3s before the tap. */
export function preloadCardAudio(card: Card | null | undefined): void {
  if (!card) return;
  if (card.audio) preparedAudio(bundledAudioUrl(card.audio));
  if (card.audioExample) preparedAudio(bundledAudioUrl(card.audioExample));
}

export function stopPlayback(): void {
  stopSpeech();
  if (!current) return;
  current.pause();
  try {
    current.currentTime = 0;
  } catch {
    /* Some browsers refuse a seek before metadata is ready. */
  }
  current = null;
}

function playUrl(url: string): Promise<void> {
  stopPlayback();
  const audio = preparedAudio(url);
  try {
    audio.currentTime = 0;
  } catch {
    /* Play from the start when the browser allows the seek. */
  }
  current = audio;
  // play() must run in the tap handler so iOS Safari allows sound.
  return audio.play();
}

/** Play the bundled MP3 from a tap. Web Speech is only used if the file fails. */
export function playCardAudio(card: Card, which: 'word' | 'example'): Promise<void> {
  const path = which === 'example' ? card.audioExample : card.audio;
  if (path) {
    return playUrl(bundledAudioUrl(path)).catch(() => {
      fallbackSpeak(card, which);
    });
  }
  fallbackSpeak(card, which);
  return Promise.resolve();
}

function fallbackSpeak(card: Card, which: 'word' | 'example'): void {
  if (card.language === 'zh') {
    speakCard(card, which);
    return;
  }
  const text = which === 'example' ? card.example : promptText(card);
  speakText(text, speechLang(card));
}
