import { describe, expect, it } from 'vitest';
import { pickRecorderMime } from './recorder';

describe('recorder mime', () => {
  it('prefers mp4 for Safari-style support lists', () => {
    const supported = new Set(['audio/mp4', 'audio/aac']);
    expect(pickRecorderMime((type) => supported.has(type))).toBe('audio/mp4');
  });

  it('falls back to webm on Chrome and Firefox', () => {
    const supported = new Set(['audio/webm;codecs=opus', 'audio/webm']);
    expect(pickRecorderMime((type) => supported.has(type))).toBe('audio/webm;codecs=opus');
  });

  it('returns undefined when nothing matches', () => {
    expect(pickRecorderMime(() => false)).toBeUndefined();
  });
});
