import type { Card } from './types';
import { speakCard, speakText, speechLang, stopSpeech } from './speech';
import { promptText } from './text';

let current: HTMLAudioElement | null = null;

export function bundledAudioUrl(path: string): string {
  return `${import.meta.env.BASE_URL}${path.replace(/^\//, '')}`;
}

export function stopPlayback(): void {
  stopSpeech();
  if (!current) return;
  current.pause();
  current.src = '';
  current = null;
}

function playUrl(url: string): Promise<void> {
  stopPlayback();
  const audio = new Audio(url);
  audio.setAttribute('playsinline', 'true');
  audio.preload = 'auto';
  current = audio;
  return audio.play();
}

/** Play the bundled MP3 from a tap. Web Speech is only used if the file fails. */
export async function playCardAudio(card: Card, which: 'word' | 'example'): Promise<void> {
  const path = which === 'example' ? card.audioExample : card.audio;
  if (path) {
    try {
      await playUrl(bundledAudioUrl(path));
      return;
    } catch {
      /* Fall through to the device voice. */
    }
  }
  if (card.language === 'zh') {
    speakCard(card, which);
    return;
  }
  const text = which === 'example' ? card.example : promptText(card);
  speakText(text, speechLang(card));
}
