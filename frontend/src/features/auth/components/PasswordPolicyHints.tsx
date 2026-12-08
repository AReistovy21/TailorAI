import { useMemo } from 'react';
import { useT } from '@/lib/i18n';
import { evaluatePasswordPolicy } from '../schemas';

export interface PasswordPolicyHintsProps {
  id: string;
  password: string;
}

export function PasswordPolicyHints({ id, password }: PasswordPolicyHintsProps) {
  const t = useT();
  const policyStatus = useMemo(() => evaluatePasswordPolicy(password), [password]);

  const hints = [
    { label: t.auth.hintMinLength, met: policyStatus.hasMinLength },
    { label: t.auth.hintUppercase, met: policyStatus.hasUppercase },
    { label: t.auth.hintSpecialChar, met: policyStatus.hasSpecialChar },
  ];

  return (
    <ul id={id} className="space-y-1 pt-1">
      {hints.map((hint) => (
        <li
          key={hint.label}
          data-met={hint.met ? 'true' : 'false'}
          className={`flex items-center gap-2 text-[12px] transition-colors ${
            hint.met ? 'text-ok' : 'text-muted-foreground'
          }`}
        >
          <span
            aria-hidden="true"
            className={`inline-block h-2 w-2 shrink-0 rounded-full border ${
              hint.met ? 'border-ok bg-ok' : 'border-faint bg-transparent'
            }`}
          />
          <span>{hint.label}</span>
        </li>
      ))}
    </ul>
  );
}
