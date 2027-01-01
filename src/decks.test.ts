import fs from 'node:fs';
import path from 'node:path';
import { describe, expect, it } from 'vitest';
import { loadCatalog } from './decks';
import { formatFrench } from './text';

const vowel = /^[aeiouàâäéèêëîïôùûüœh]/i;
const tone = /[āáǎàēéěèīíǐìōóǒòūúǔùǖǘǚǜ]/;

describe('decks', () => {
  const { decks, planned } = loadCatalog();
  const cards = decks.flatMap((deck) => deck.cards);
  const family = decks.find((deck) => deck.id === 'family-life');

  it('keeps the original family-life deck and its card ids', () => {
    expect(family?.cards).toHaveLength(169);
    expect(family?.cards[0]?.id).toBe('greet-bonjour');
    expect(family?.cards[168]?.id).toBe('phrase-anniversaire');
    expect(family?.language).toBe('fr');
  });

  it('adds the new French decks after family life, then Chinese', () => {
    expect(decks.map((deck) => deck.id)).toEqual([
      'family-life',
      'food-meals',
      'home-household',
      'time-calendar',
      'travel',
      'health',
      'work',
      'civic-life',
      'chinese-starter',
    ]);
    for (const id of ['food-meals', 'home-household', 'time-calendar', 'travel']) {
      const count = decks.find((deck) => deck.id === id)?.cards.length ?? 0;
      expect(count).toBeGreaterThanOrEqual(35);
      expect(count).toBeLessThanOrEqual(40);
    }
    for (const id of ['health', 'work', 'civic-life']) {
      const count = decks.find((deck) => deck.id === id)?.cards.length ?? 0;
      expect(count).toBeGreaterThanOrEqual(100);
      expect(count).toBeLessThanOrEqual(150);
    }
    expect(planned.map((deck) => deck.id)).toEqual(['b2-core']);
  });

  it('lists the new decks in index.json', () => {
    const index = JSON.parse(fs.readFileSync('decks/index.json', 'utf8')) as { files: string[] };
    expect(index.files).toEqual(expect.arrayContaining(['health.json', 'work.json', 'civic-life.json', 'chinese-starter.json']));
  });

  it('keeps every card id unique across all decks', () => {
    const seen = new Set<string>();
    for (const card of cards) {
      expect(seen.has(card.id), card.id).toBe(false);
      seen.add(card.id);
    }
    expect(seen.size).toBe(cards.length);
  });

  it('gives every card a bundled audio file that exists', () => {
    for (const card of cards) {
      expect(card.audio, `${card.id} needs bundled audio`).toBeTruthy();
      const audioFile = path.join('public', card.audio ?? '');
      expect(fs.existsSync(audioFile), `${card.id} ${card.audio}`).toBe(true);
      expect(fs.statSync(audioFile).size).toBeGreaterThan(400);
      if (card.audioExample) {
        const exampleFile = path.join('public', card.audioExample);
        expect(fs.existsSync(exampleFile), `${card.id} ${card.audioExample}`).toBe(true);
      }
    }
  });

  it('does not repeat a French headword', () => {
    const seen = new Set<string>();
    for (const card of cards.filter((item) => item.language === 'fr')) {
      const key = card.french.toLowerCase().normalize('NFC').replace(/[.…?]/g, '').replace(/\s+/g, ' ').trim();
      expect(seen.has(key), card.id).toBe(false);
      seen.add(key);
    }
  });

  it('gives every French card a picture and a real article', () => {
    for (const card of cards.filter((item) => item.language === 'fr')) {
      expect(card.example.length).toBeGreaterThan(0);
      expect(card.exampleEn.length).toBeGreaterThan(0);
      if (card.article === "l'") expect(vowel.test(card.french), card.id).toBe(true);
      if (card.article === 'le' || card.article === 'la') expect(vowel.test(card.french), card.id).toBe(false);
      const file = path.join('public/icons', card.icon);
      expect(fs.existsSync(file), `${card.id} ${card.icon}`).toBe(true);
      expect(fs.readFileSync(file, 'utf8')).toContain('<svg');
      expect(formatFrench(card).length).toBeGreaterThan(1);
      if (card.article && card.audioSource === 'lingua-libre') {
        const credit = (card.audioCredit ?? '').toLowerCase().replaceAll('’', "'");
        const spoken = formatFrench(card).toLowerCase();
        expect(credit.includes(spoken) || credit.includes(spoken.replaceAll(' ', '_')), `${card.id} human audio must include the article`).toBe(true);
      }
      if (card.article && card.audioSource !== 'lingua-libre') {
        expect(card.audioSource, card.id).toBe('edge-tts');
      }
      expect(card.audio, `${card.id} needs bundled audio`).toBeTruthy();
      const audioFile = path.join('public', card.audio ?? '');
      expect(fs.existsSync(audioFile), `${card.id} ${card.audio}`).toBe(true);
      expect(fs.statSync(audioFile).size).toBeGreaterThan(400);
      if (card.audioExample) {
        const exampleFile = path.join('public', card.audioExample);
        expect(fs.existsSync(exampleFile), `${card.id} ${card.audioExample}`).toBe(true);
      }
      if (card.photo) {
        const photoFile = path.join('public', card.photo);
        expect(fs.existsSync(photoFile), `${card.id} ${card.photo}`).toBe(true);
        expect(fs.statSync(photoFile).size).toBeGreaterThan(800);
      }
    }
  });

  it('gives concrete noun cards real photos for Photo test', () => {
    const photos = cards.filter((card) => card.language === 'fr' && card.photo);
    expect(photos.length).toBeGreaterThanOrEqual(120);
    for (const card of photos) {
      expect(card.photo?.startsWith('photos/')).toBe(true);
      expect(card.photoCredit?.length).toBeGreaterThan(8);
    }
  });

  it('teaches strokes, five radicals, and 50 simple HSK 1 characters', () => {
    const chinese = cards.filter((card) => card.language === 'zh');
    const byTopic = (topic: string) => chinese.filter((card) => card.topic === topic);
    expect(byTopic('strokes')).toHaveLength(8);
    expect(byTopic('radicals').map((card) => card.french)).toEqual(['人', '口', '水', '木', '女']);
    expect(byTopic('hsk1')).toHaveLength(50);
    const strokes = byTopic('hsk1').map((card) => card.strokes ?? 0);
    const sorted = [...strokes].sort((a, b) => a - b);
    expect(strokes).toEqual(sorted);
    for (const card of chinese) {
      expect(card.pinyin && (tone.test(card.pinyin) || /neutral/i.test(card.pinyin)), `${card.id} ${card.pinyin}`).toBe(true);
      expect(card.radical?.length).toBeGreaterThan(0);
      expect(card.hook?.length).toBeGreaterThan(0);
      expect(card.strokeOrderUrl?.startsWith('https://')).toBe(true);
      if (card.traditional) expect(card.traditional).not.toBe(card.french);
      expect(card.audio?.startsWith('audio/zh/'), `${card.id} needs Mandarin audio`).toBe(true);
    }
    for (const id of ['zh-dian', 'zh-heng', 'zh-shu', 'zh-gou', 'zh-ti', 'zh-pie', 'zh-na']) {
      const card = chinese.find((item) => item.id === id);
      expect(card?.audio, `${id} stroke audio`).toBe(`audio/zh/${id}.mp3`);
    }
  });
});
