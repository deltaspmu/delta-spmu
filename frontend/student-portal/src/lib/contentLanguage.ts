import { useSyncExternalStore } from 'react';
import i18n from '@/i18n/i18n';

/**
 * Language of instruction for COURSE CONTENT (titles, descriptions, lessons,
 * quizzes). Separate from the app/UI language so a student can, for example,
 * use the app in Amharic while studying a course in English.
 *
 * - Changing the app language (header toggle) also sets the content language.
 * - The course page's "Language of instruction" switch changes only this.
 * One global preference, persisted per browser.
 */
export type ContentLang = 'en' | 'am';

const STORAGE_KEY = 'deltaspmu_content_lang';

function normalise(lng: string | null | undefined): ContentLang {
  return (lng || '').toLowerCase().startsWith('am') ? 'am' : 'en';
}

function readStored(): ContentLang | null {
  try {
    const v = window.localStorage.getItem(STORAGE_KEY);
    return v === 'am' || v === 'en' ? v : null;
  } catch {
    return null;
  }
}

let current: ContentLang =
  readStored() ?? normalise(i18n.resolvedLanguage || i18n.language);
const listeners = new Set<() => void>();

export function setContentLang(lang: ContentLang) {
  if (lang === current) return;
  current = lang;
  try {
    window.localStorage.setItem(STORAGE_KEY, lang);
  } catch {
    /* storage unavailable — keep the in-memory choice */
  }
  listeners.forEach((l) => l());
}

export function getContentLang(): ContentLang {
  return current;
}

// The app-language toggle also switches the language of instruction.
i18n.on('languageChanged', (lng) => setContentLang(normalise(lng)));

function subscribe(cb: () => void) {
  listeners.add(cb);
  return () => listeners.delete(cb);
}

export function useContentLang(): ContentLang {
  return useSyncExternalStore(subscribe, getContentLang, getContentLang);
}
