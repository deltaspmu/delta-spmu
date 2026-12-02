import type { ContentLang } from '@/lib/contentLanguage';

/**
 * Pick the Amharic sibling (`<field>_am`) of a content field when the
 * language of instruction is Amharic and a translation exists; otherwise the
 * English value. Every API payload carries both, so switching is instant.
 */
export function loc(obj: any, field: string, lang: ContentLang): string {
  if (!obj) return '';
  if (lang === 'am') {
    const am = obj[`${field}_am`];
    if (typeof am === 'string' && stripTags(am).trim()) return am;
  }
  const v = obj[field];
  return v == null ? '' : String(v);
}

/** True when `loc` would fall back to English for a non-empty English field. */
export function isFallback(obj: any, field: string, lang: ContentLang): boolean {
  if (lang !== 'am' || !obj) return false;
  const en = obj[field];
  if (!en || !stripTags(String(en)).trim()) return false;
  const am = obj[`${field}_am`];
  return !(typeof am === 'string' && stripTags(am).trim());
}

/** Whether a course has any Amharic content worth offering. */
export function hasAmharic(course: any): boolean {
  if (!course) return false;
  return !!(
    (course.title_am || '').trim() ||
    (course.short_introduction_am || '').trim() ||
    stripTags(course.description_am || '').trim()
  );
}

function stripTags(html: string): string {
  return html.replace(/<[^>]*>/g, '');
}
