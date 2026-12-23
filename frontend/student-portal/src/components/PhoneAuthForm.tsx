import { useEffect, useState, type FormEvent, type ReactNode } from 'react';
import { useTranslation } from 'react-i18next';
import { Loader2 } from 'lucide-react';
import {
  completePhoneSignup,
  linkPhone,
  requestPhoneCode,
  verifyPhoneCode,
  type PhoneAuthResult,
} from '@/api/client';

type Step = 'phone' | 'code' | 'existing' | 'name';

interface PhoneAuthFormProps {
  /** `login` signs in or signs up; `link` adds the number to the current account. */
  purpose: 'login' | 'link';
  onDone: () => void;
  /** Existing email student: log in by email, then link using this ticket. */
  onUseEmail?: (ticket: string) => void;
}

const inputClass =
  'w-full rounded-lg border border-dark/10 bg-white py-3 px-4 text-dark placeholder:text-dark/30 transition-all focus:border-primary-dark focus:ring-4 focus:ring-primary/15 outline-none shadow-sm hover:border-dark/20';
const primaryButton =
  'w-full rounded-lg bg-dark py-3 text-white font-semibold tracking-wide transition-all hover:bg-dark-light disabled:opacity-60 disabled:cursor-not-allowed flex items-center justify-center gap-2';
const secondaryButton =
  'w-full rounded-lg border border-dark/15 bg-white py-3 text-dark font-medium transition-colors hover:bg-dark/5 disabled:opacity-60';
const linkButton =
  'text-sm text-primary-dark font-medium hover:text-dark disabled:text-dark/40 disabled:cursor-not-allowed';

export default function PhoneAuthForm({ purpose, onDone, onUseEmail }: PhoneAuthFormProps) {
  const { t } = useTranslation('pages');
  const [step, setStep] = useState<Step>('phone');
  const [phone, setPhone] = useState('');
  const [code, setCode] = useState('');
  const [fullName, setFullName] = useState('');
  const [ticket, setTicket] = useState('');
  const [error, setError] = useState('');
  const [busy, setBusy] = useState(false);
  const [cooldown, setCooldown] = useState(0);

  useEffect(() => {
    if (cooldown <= 0) return;
    const timer = setTimeout(() => setCooldown(cooldown - 1), 1000);
    return () => clearTimeout(timer);
  }, [cooldown]);

  /** Run a request, showing its error. Returns the result only on success. */
  const run = async (request: () => Promise<PhoneAuthResult>) => {
    setError('');
    setBusy(true);
    try {
      const result = await request();
      if (result.ok) return result;
      setError(t(`phone_auth.errors.${result.error}`, t('phone_auth.errors.generic')));
      if (result.error === 'ticket_expired') setStep('phone');
      return result;
    } catch {
      setError(t('phone_auth.errors.generic'));
      return null;
    } finally {
      setBusy(false);
    }
  };

  const sendCode = async () => {
    const result = await run(() => requestPhoneCode(phone));
    if (!result) return;
    if (result.ok) {
      setCode('');
      setCooldown(result.resend_after ?? 60);
      setStep('code');
    } else if (result.error === 'cooldown') {
      // A code is already on its way to this number, so let them enter it.
      setError('');
      setCooldown(result.retry_after ?? 60);
      setStep('code');
    }
  };

  const checkCode = async (value: string) => {
    const result = await run(() =>
      purpose === 'link' ? linkPhone({ phone, code: value }) : verifyPhoneCode(phone, value)
    );
    if (!result?.ok) {
      setCode('');
      return;
    }
    if (result.status === 'new_number' && result.ticket) {
      setTicket(result.ticket);
      setStep(result.existing_account ? 'existing' : 'name');
      return;
    }
    onDone();
  };

  const submit = (action: () => void) => (e: FormEvent) => {
    e.preventDefault();
    if (!busy) action();
  };

  const submitButton = (label: string, disabled = false): ReactNode => (
    <button type="submit" disabled={busy || disabled} className={primaryButton}>
      {busy && <Loader2 className="h-4 w-4 animate-spin" />}
      {label}
    </button>
  );

  return (
    <div>
      {error && (
        <div
          role="alert"
          className="mb-5 rounded-lg bg-red-50 border border-red-200 px-4 py-3 text-sm text-red-700"
        >
          {error}
        </div>
      )}

      {step === 'phone' && (
        <form onSubmit={submit(sendCode)} className="space-y-5">
          <div>
            <label htmlFor="phone" className="block text-sm font-medium text-dark/80 mb-1.5">
              {t('phone_auth.phone_label')}
            </label>
            <input
              id="phone"
              type="tel"
              inputMode="tel"
              autoComplete="tel"
              value={phone}
              onChange={(e) => setPhone(e.target.value)}
              placeholder="09 11 22 33 44"
              className={inputClass}
            />
            <p className="mt-1.5 text-xs text-dark/50">{t('phone_auth.phone_hint')}</p>
          </div>
          {submitButton(t('phone_auth.send_code'), !phone.trim())}
        </form>
      )}

      {step === 'code' && (
        <form onSubmit={submit(() => checkCode(code))} className="space-y-5">
          <div>
            <label htmlFor="code" className="block text-sm font-medium text-dark/80 mb-1.5">
              {t('phone_auth.code_label', { phone })}
            </label>
            <input
              id="code"
              type="text"
              inputMode="numeric"
              autoComplete="one-time-code"
              autoFocus
              maxLength={6}
              value={code}
              disabled={busy}
              onChange={(e) => {
                const value = e.target.value.replace(/\D/g, '');
                setCode(value);
                if (value.length === 6) void checkCode(value);
              }}
              placeholder="000000"
              className={`${inputClass} text-center text-2xl tracking-[0.4em]`}
            />
          </div>
          {submitButton(t('phone_auth.confirm'), code.length !== 6)}
          <div className="flex items-center justify-between gap-4">
            <button
              type="button"
              className={linkButton}
              onClick={() => {
                setError('');
                setStep('phone');
              }}
            >
              {t('phone_auth.change_number')}
            </button>
            <button
              type="button"
              className={linkButton}
              disabled={busy || cooldown > 0}
              onClick={() => void sendCode()}
            >
              {cooldown > 0
                ? t('phone_auth.resend_in', { seconds: cooldown })
                : t('phone_auth.resend')}
            </button>
          </div>
        </form>
      )}

      {step === 'existing' && (
        <div className="space-y-4">
          <p className="text-sm text-dark/70 leading-relaxed">{t('phone_auth.existing_message')}</p>
          <button type="button" className={primaryButton} onClick={() => onUseEmail?.(ticket)}>
            {t('phone_auth.existing_login')}
          </button>
          <button type="button" className={secondaryButton} onClick={() => setStep('name')}>
            {t('phone_auth.existing_new')}
          </button>
        </div>
      )}

      {step === 'name' && (
        <form
          onSubmit={submit(async () => {
            const result = await run(() => completePhoneSignup(ticket, fullName));
            if (result?.ok) onDone();
          })}
          className="space-y-5"
        >
          <div>
            <label htmlFor="fullName" className="block text-sm font-medium text-dark/80 mb-1.5">
              {t('phone_auth.name_label')}
            </label>
            <input
              id="fullName"
              type="text"
              autoComplete="name"
              autoFocus
              value={fullName}
              onChange={(e) => setFullName(e.target.value)}
              className={inputClass}
            />
            <p className="mt-1.5 text-xs text-dark/50">{t('phone_auth.name_hint')}</p>
          </div>
          {submitButton(t('phone_auth.finish'), !fullName.trim())}
        </form>
      )}
    </div>
  );
}
