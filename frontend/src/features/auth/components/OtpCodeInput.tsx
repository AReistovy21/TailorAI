import {
  type ClipboardEvent,
  forwardRef,
  type KeyboardEvent,
  useImperativeHandle,
  useRef,
} from 'react';
import { useT } from '@/lib/i18n';

export const OTP_CODE_LENGTH = 6;

export interface OtpCodeInputHandle {
  focusBox: (index: number) => void;
}

export interface OtpCodeInputProps {
  digits: string[];
  onChange: (nextDigits: string[]) => void;
  onClearError?: () => void;
  disabled?: boolean;
  hasError?: boolean;
}

export const OtpCodeInput = forwardRef<OtpCodeInputHandle, OtpCodeInputProps>(
  function OtpCodeInput(
    { digits, onChange, onClearError, disabled = false, hasError = false },
    ref,
  ) {
    const t = useT();
    const inputRefs = useRef<Array<HTMLInputElement | null>>([]);

    const focusBox = (index: number) => {
      const clamped = Math.max(0, Math.min(OTP_CODE_LENGTH - 1, index));
      inputRefs.current[clamped]?.focus();
    };

    useImperativeHandle(ref, () => ({ focusBox }), []);

    const handleDigitChange = (index: number, rawValue: string) => {
      if (disabled) {
        return;
      }
      const clean = rawValue.replace(/\D/g, '');
      onClearError?.();

      if (clean.length === 0) {
        const next = [...digits];
        next[index] = '';
        onChange(next);
        return;
      }

      if (clean.length > 1) {
        const chars = clean.slice(0, OTP_CODE_LENGTH - index).split('');
        const next = [...digits];
        chars.forEach((ch, offset) => {
          next[index + offset] = ch;
        });
        onChange(next);
        focusBox(Math.min(OTP_CODE_LENGTH - 1, index + chars.length));
        return;
      }

      const next = [...digits];
      next[index] = clean;
      onChange(next);
      if (index < OTP_CODE_LENGTH - 1) {
        focusBox(index + 1);
      }
    };

    const handleKeyDown = (index: number, event: KeyboardEvent<HTMLInputElement>) => {
      if (disabled) {
        return;
      }
      if (event.key === 'Backspace') {
        if (digits[index]) {
          event.preventDefault();
          const next = [...digits];
          next[index] = '';
          onChange(next);
          return;
        }
        if (index > 0) {
          event.preventDefault();
          const next = [...digits];
          next[index - 1] = '';
          onChange(next);
          focusBox(index - 1);
        }
        return;
      }

      if (event.key === 'ArrowLeft' && index > 0) {
        event.preventDefault();
        focusBox(index - 1);
      } else if (event.key === 'ArrowRight' && index < OTP_CODE_LENGTH - 1) {
        event.preventDefault();
        focusBox(index + 1);
      }
    };

    const handlePaste = (index: number, event: ClipboardEvent<HTMLInputElement>) => {
      if (disabled) {
        return;
      }
      const pasted = event.clipboardData.getData('text').replace(/\D/g, '');
      if (pasted.length === 0) {
        return;
      }
      event.preventDefault();
      onClearError?.();

      const start = pasted.length >= OTP_CODE_LENGTH ? 0 : index;
      const chars = pasted.slice(0, OTP_CODE_LENGTH - start).split('');
      const next = [...digits];
      chars.forEach((ch, offset) => {
        next[start + offset] = ch;
      });
      onChange(next);
      focusBox(Math.min(OTP_CODE_LENGTH - 1, start + chars.length - 1));
    };

    return (
      <div className="grid grid-cols-6 gap-2.5">
        {digits.map((digit, index) => (
          <input
            key={index}
            ref={(el) => {
              inputRefs.current[index] = el;
            }}
            type="text"
            inputMode="numeric"
            pattern="[0-9]*"
            autoComplete={index === 0 ? 'one-time-code' : 'off'}
            spellCheck={false}
            maxLength={OTP_CODE_LENGTH}
            disabled={disabled}
            aria-label={`${t.auth.verify.digitAriaPrefix} ${index + 1} ${t.auth.verify.digitAriaOf} ${OTP_CODE_LENGTH}`}
            aria-invalid={hasError ? 'true' : 'false'}
            value={digit}
            onChange={(event) => handleDigitChange(index, event.target.value)}
            onKeyDown={(event) => handleKeyDown(index, event)}
            onPaste={(event) => handlePaste(index, event)}
            className={`h-12 w-full rounded-field border bg-page text-center font-mono text-lg font-semibold tabular-nums text-ink transition-colors focus:outline-none focus:ring-2 focus:ring-accent/30 disabled:cursor-not-allowed disabled:opacity-50 ${
              hasError
                ? 'border-danger focus:border-danger'
                : 'border-border focus:border-accent'
            }`}
          />
        ))}
      </div>
    );
  },
);
