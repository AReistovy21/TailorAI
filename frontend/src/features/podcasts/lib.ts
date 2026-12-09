import type { Segment } from './api';

export const clampSegment = (i: number, count: number) => Math.max(0, Math.min(i, count - 1));

/** Voices of the podcast language (prefix of `lang`); all voices when none matches. */
export function filterVoices(voices: SpeechSynthesisVoice[], language: string): SpeechSynthesisVoice[] {
  const own = voices.filter((v) => v.lang.toLowerCase().replace('_', '-').startsWith(language));
  return own.length > 0 ? own : voices;
}

/** Minutes to read the script aloud: about 150 words per minute at speed 1. */
export function estimateMinutes(segments: Segment[], speed: number): number {
  const words = segments.reduce((n, s) => n + s.text.split(/\s+/).filter(Boolean).length, 0);
  return Math.round(words / 150 / speed);
}

export const voiceForSpeaker = (voices: SpeechSynthesisVoice[], saved: Partial<Record<'A' | 'B', string>>, speaker: 'A' | 'B') =>
  voices.find((v) => v.name === saved[speaker]) ?? null;

const PREFS_KEY = 'podcastPrefs';
export interface Prefs {
  speed: number;
  voices: Partial<Record<'A' | 'B', string>>;
}
export function loadPrefs(): Prefs {
  try {
    const p = JSON.parse(localStorage.getItem(PREFS_KEY) ?? '{}') as Partial<Prefs>;
    return { speed: typeof p.speed === 'number' ? p.speed : 1, voices: p.voices ?? {} };
  } catch {
    return { speed: 1, voices: {} };
  }
}
export const savePrefs = (p: Prefs) => localStorage.setItem(PREFS_KEY, JSON.stringify(p));
