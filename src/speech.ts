import type { Card } from './types';
import { promptText } from './text';

let voicesReady = false;

function normalizeLang(lang: string): string {
  return lang.toLowerCase().replaceAll('_', '-');
}

function voiceFor(lang: string): SpeechSynthesisVoice | null {
  if (!('speechSynthesis' in window)) return null;
  const voices = window.speechSynthesis.getVoices();
  if (voices.length === 0) return null;
  const want = normalizeLang(lang);
  const prefix = want.slice(0, 2);
  return (
    voices.find((voice) => normalizeLang(voice.lang) === want) ??
    voices.find((voice) => normalizeLang(voice.lang).startsWith(prefix)) ??
    null
  );
}

export function prepareVoices(): void {
  if (voicesReady || !('speechSynthesis' in window)) return;
  voicesReady = true;
  window.speechSynthesis.getVoices();
  window.speechSynthesis.addEventListener('voiceschanged', () => {
    window.speechSynthesis.getVoices();
  });
}

export function canSpeak(): boolean {
  return 'speechSynthesis' in window;
}

export function speechLang(card: Card): 'fr-FR' | 'zh-CN' {
  return card.language === 'zh' ? 'zh-CN' : 'fr-FR';
}

/** Speak from a tap so iOS Safari allows it. French uses fr-FR, Chinese zh-CN. */
export function speakText(text: string, lang: 'fr-FR' | 'zh-CN'): void {
  if (!canSpeak() || !text.trim()) return;
  const utter = new SpeechSynthesisUtterance(text);
  utter.lang = lang;
  utter.rate = lang === 'zh-CN' ? 0.85 : 0.92;
  const voice = voiceFor(lang);
  if (voice) utter.voice = voice;
  if (window.speechSynthesis.speaking || window.speechSynthesis.pending) {
    window.speechSynthesis.cancel();
  }
  window.speechSynthesis.speak(utter);
}

export function speakCard(card: Card, which: 'word' | 'example'): void {
  const text = which === 'example' ? card.example : promptText(card);
  speakText(text, speechLang(card));
}

export function stopSpeech(): void {
  if ('speechSynthesis' in window) window.speechSynthesis.cancel();
}
