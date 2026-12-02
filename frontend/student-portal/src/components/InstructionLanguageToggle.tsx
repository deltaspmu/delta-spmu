import { useTranslation } from 'react-i18next';
import { Languages } from 'lucide-react';
import { cn } from '@/lib/utils';
import { setContentLang, useContentLang, type ContentLang } from '@/lib/contentLanguage';

/**
 * "Language of instruction: English | አማርኛ" — picks the course-content
 * language independently of the app/UI language.
 *
 * `amharicAvailable=false` disables the Amharic option (with a hint) for
 * courses that haven't been translated yet.
 */
export default function InstructionLanguageToggle({
  amharicAvailable = true,
  variant = 'default',
  className,
}: {
  amharicAvailable?: boolean;
  variant?: 'default' | 'compact' | 'onDark';
  className?: string;
}) {
  const { t } = useTranslation();
  const lang = useContentLang();
  // Never show Amharic as selected when the course has none to show.
  const active: ContentLang = amharicAvailable ? lang : 'en';

  const options: { value: ContentLang; label: string; lang: string }[] = [
    { value: 'en', label: 'English', lang: 'en' },
    { value: 'am', label: 'አማርኛ', lang: 'am' },
  ];

  const compact = variant === 'compact';
  const onDark = variant === 'onDark';

  return (
    <div className={cn('flex flex-wrap items-center gap-x-3 gap-y-1.5', className)}>
      {!compact && (
        <span
          className={cn(
            'inline-flex items-center gap-1.5 text-xs font-semibold uppercase tracking-wide',
            onDark ? 'text-white/70' : 'text-gray-500'
          )}
        >
          <Languages className="w-3.5 h-3.5" />
          {t('content_language.label')}
        </span>
      )}
      <div
        role="radiogroup"
        aria-label={t('content_language.label')}
        className={cn(
          'inline-flex items-center rounded-full p-1 gap-1',
          onDark ? 'bg-white/10 ring-1 ring-white/20' : 'bg-white ring-1 ring-gray-200 shadow-sm'
        )}
      >
        {compact && <Languages className="w-3.5 h-3.5 mx-1 text-gray-400" aria-hidden />}
        {options.map((opt) => {
          const selected = active === opt.value;
          const disabled = opt.value === 'am' && !amharicAvailable;
          return (
            <button
              key={opt.value}
              type="button"
              role="radio"
              aria-checked={selected}
              lang={opt.lang}
              disabled={disabled}
              title={disabled ? t('content_language.amharic_coming_soon') : undefined}
              onClick={() => setContentLang(opt.value)}
              className={cn(
                'rounded-full font-medium transition-colors',
                compact ? 'px-2.5 py-1 text-xs' : 'px-4 py-1.5 text-sm',
                opt.value === 'am' && 'font-ethiopic',
                selected
                  ? onDark
                    ? 'bg-primary text-dark shadow-sm'
                    : 'bg-dark text-white shadow-sm'
                  : onDark
                    ? 'text-white/80 hover:bg-white/10'
                    : 'text-gray-600 hover:bg-gray-100',
                disabled && 'opacity-40 cursor-not-allowed hover:bg-transparent'
              )}
            >
              {opt.label}
            </button>
          );
        })}
      </div>
      {!compact && !amharicAvailable && (
        <span className={cn('text-xs', onDark ? 'text-white/60' : 'text-gray-400')}>
          {t('content_language.amharic_coming_soon')}
        </span>
      )}
    </div>
  );
}
