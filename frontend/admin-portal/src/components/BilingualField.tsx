import { useState, type ReactNode } from 'react';
import RichTextEditor from '@/components/RichTextEditor';

/**
 * English + optional Amharic field pairs for course/quiz authoring.
 *
 * English stays the required source of truth; the Amharic value is optional
 * and is shown to students whose language of instruction is Amharic (falling
 * back to English when it's empty).
 */

const inputCls =
  'w-full px-3 py-2 border border-gray-300 rounded-lg text-sm focus:border-primary focus:ring-2 focus:ring-primary/20 outline-none';
const amInputCls =
  'w-full px-3 py-2 border border-dashed border-gray-300 bg-amber-50/30 rounded-lg text-sm font-ethiopic focus:border-primary focus:ring-2 focus:ring-primary/20 focus:bg-white outline-none';

export const AM_LABEL = 'አማርኛ';

export function AmharicBadge({ filled }: { filled: boolean }) {
  return (
    <span
      className={`inline-flex items-center gap-1 px-1.5 py-0.5 rounded text-[10px] font-semibold font-ethiopic ${
        filled ? 'bg-emerald-50 text-emerald-700' : 'bg-gray-100 text-gray-400'
      }`}
      title={filled ? 'Amharic translation added' : 'No Amharic translation yet'}
    >
      {AM_LABEL}
      <span className={`w-1.5 h-1.5 rounded-full ${filled ? 'bg-emerald-500' : 'bg-gray-300'}`} />
    </span>
  );
}

type InputProps = {
  label?: ReactNode;
  required?: boolean;
  value: string;
  onChange: (v: string) => void;
  valueAm: string;
  onChangeAm: (v: string) => void;
  placeholder?: string;
  placeholderAm?: string;
  multiline?: boolean;
  rows?: number;
  maxLength?: number;
  /** Compact = no outer label, smaller Amharic label (used inline in lists). */
  compact?: boolean;
  className?: string;
};

/** A text input (or textarea) with an optional Amharic field stacked below it. */
export function BilingualInput({
  label,
  required,
  value,
  onChange,
  valueAm,
  onChangeAm,
  placeholder,
  placeholderAm,
  multiline,
  rows = 3,
  maxLength,
  compact,
  className,
}: InputProps) {
  const Field = multiline ? 'textarea' : 'input';
  return (
    <div className={className}>
      {label && (
        <label className="block text-sm font-medium text-gray-700 mb-1">
          {label} {required && <span className="text-red-500">*</span>}
        </label>
      )}
      <Field
        className={inputCls}
        value={value}
        onChange={(e) => onChange(e.target.value)}
        placeholder={placeholder}
        maxLength={maxLength}
        {...(multiline ? { rows } : { type: 'text' })}
      />
      <div className={compact ? 'mt-1' : 'mt-1.5'}>
        {!compact && (
          <span className="block text-xs font-medium text-gray-500 mb-1">
            <span className="font-ethiopic">{AM_LABEL}</span> (optional)
          </span>
        )}
        <Field
          className={amInputCls}
          value={valueAm}
          onChange={(e) => onChangeAm(e.target.value)}
          placeholder={placeholderAm ?? (compact ? `${AM_LABEL} (optional)` : 'Amharic translation')}
          maxLength={maxLength}
          lang="am"
          {...(multiline ? { rows } : { type: 'text' })}
        />
      </div>
    </div>
  );
}

type RichProps = {
  label?: ReactNode;
  required?: boolean;
  value: string;
  onChange: (html: string) => void;
  valueAm: string;
  onChangeAm: (html: string) => void;
  placeholder?: string;
  uploadDocname?: string;
};

function hasText(html: string) {
  return !!(html || '').replace(/<[^>]*>/g, '').trim() || /<(img|iframe|video)/i.test(html || '');
}

/** Rich-text editor with an English | አማርኛ tab switch. */
export function BilingualRichText({
  label,
  required,
  value,
  onChange,
  valueAm,
  onChangeAm,
  placeholder,
  uploadDocname,
}: RichProps) {
  const [tab, setTab] = useState<'en' | 'am'>('en');
  const amFilled = hasText(valueAm);
  const tabCls = (active: boolean) =>
    `px-3 py-1 rounded-md text-xs font-medium transition-colors ${
      active ? 'bg-dark text-white shadow-sm' : 'text-gray-600 hover:bg-gray-50'
    }`;
  return (
    <div>
      <div className="flex items-center justify-between gap-2 mb-1">
        {label ? (
          <label className="block text-sm font-medium text-gray-700">
            {label} {required && <span className="text-red-500">*</span>}
          </label>
        ) : (
          <span />
        )}
        <div className="bg-white rounded-lg border border-gray-200 p-0.5 inline-flex gap-0.5" role="tablist">
          <button type="button" role="tab" aria-selected={tab === 'en'} className={tabCls(tab === 'en')} onClick={() => setTab('en')}>
            English
          </button>
          <button type="button" role="tab" aria-selected={tab === 'am'} className={`${tabCls(tab === 'am')} inline-flex items-center gap-1.5`} onClick={() => setTab('am')}>
            <span className="font-ethiopic">{AM_LABEL}</span>
            <span className={`w-1.5 h-1.5 rounded-full ${amFilled ? 'bg-emerald-500' : 'bg-gray-300'}`} />
          </button>
        </div>
      </div>
      {/* Both editors stay mounted so switching tabs never loses editor state. */}
      <div className={tab === 'en' ? '' : 'hidden'}>
        <RichTextEditor content={value} onChange={onChange} placeholder={placeholder} uploadDocname={uploadDocname} />
      </div>
      <div className={tab === 'am' ? 'font-ethiopic' : 'hidden'} lang="am">
        <RichTextEditor
          content={valueAm}
          onChange={onChangeAm}
          placeholder="Amharic translation (optional) — leave empty to show the English version"
          uploadDocname={uploadDocname}
        />
      </div>
    </div>
  );
}
