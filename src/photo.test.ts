import { describe, expect, it } from 'vitest';
import { hasPhoto } from './text';

describe('photo cards', () => {
  it('treats only French cards with a photo path as photo-backed', () => {
    expect(hasPhoto({ language: 'fr', photo: 'photos/food-pain.webp' })).toBe(true);
    expect(hasPhoto({ language: 'fr' })).toBe(false);
    expect(hasPhoto({ language: 'zh', photo: 'photos/nope.webp' })).toBe(false);
  });
});
