import { Lock } from 'lucide-react';
import type { UseFormRegisterReturn } from 'react-hook-form';
import { GLASS_INSET_CLASS } from '@/components/ui/GlassPanel';
import { cn } from '@/lib/utils';
import type { VerificationCopy } from '../i18n';
import {
  VERIFICATION_GATES,
  type VerificationGate,
  type VerificationLanguage,
} from '../schemas';

export interface GateControlsSectionProps {
  idPrefix: string;
  copy: VerificationCopy;
  languageValue: VerificationLanguage;
  languageRegister: UseFormRegisterReturn;
  selectedGates: VerificationGate[];
  onToggleGate: (gate: VerificationGate) => void;
  sandboxGatesAllowed: boolean;
  gatesError?: string;
  timeoutRegister: UseFormRegisterReturn;
  timeoutError?: string;
}

export function GateControlsSection({
  idPrefix,
  copy,
  languageValue,
  languageRegister,
  selectedGates,
  onToggleGate,
  sandboxGatesAllowed,
  gatesError,
  timeoutRegister,
  timeoutError,
}: GateControlsSectionProps) {
  const isJson = languageValue === 'json';
  const executeSelected = selectedGates.includes('execute');

  const gateMeta: Record<VerificationGate, { label: string; description: string; sandbox: boolean }> = {
    syntax: {
      label: copy.gates.syntaxLabel,
      description: copy.gates.syntaxDescription,
      sandbox: false,
    },
    lint: {
      label: copy.gates.lintLabel,
      description: copy.gates.lintDescription,
      sandbox: true,
    },
    execute: {
      label: copy.gates.executeLabel,
      description: copy.gates.executeDescription,
      sandbox: true,
    },
  };

  return (
    <div className="space-y-4">
      <div className="min-w-0">
        <label htmlFor={`${idPrefix}-language`} className="block text-xs font-medium text-muted">
          {copy.verifyForm.languageLabel}
        </label>
        <select
          id={`${idPrefix}-language`}
          className={cn(
            GLASS_INSET_CLASS,
            'mt-1.5 w-full px-3.5 py-2.5 text-xs text-ink focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent',
          )}
          style={{ backgroundColor: '#0e0f12', color: '#f4f4f5' }}
          {...languageRegister}
        >
          <option value="python">{copy.verifyForm.pythonOption}</option>
          <option value="json">{copy.verifyForm.jsonOption}</option>
        </select>
      </div>

      <fieldset className="space-y-2">
        <legend className="text-xs font-medium text-muted">{copy.gates.legend}</legend>
        <div className="space-y-2">
          {VERIFICATION_GATES.map((gate) => {
            const meta = gateMeta[gate];
            const disabledForJson = meta.sandbox && isJson;
            const disabledForSandbox = meta.sandbox && !sandboxGatesAllowed;
            const isDisabled = disabledForJson || disabledForSandbox;
            const checked = !isDisabled && selectedGates.includes(gate);

            const labelId = `${idPrefix}-gate-${gate}-label`;
            const descId = `${idPrefix}-gate-${gate}-desc`;

            return (
              <label
                key={gate}
                className={cn(
                  'flex items-start gap-2.5 rounded-[14px] border p-3 transition-colors focus-within:ring-2 focus-within:ring-accent',
                  isDisabled
                    ? 'cursor-not-allowed border-dashed border-white/15 bg-page/40 opacity-65'
                    : checked
                      ? 'cursor-pointer border-accent bg-accent/10'
                      : 'cursor-pointer border-white/10 bg-page/65 hover:border-white/25',
                )}
              >
                <input
                  type="checkbox"
                  name={`${idPrefix}-gate-${gate}`}
                  aria-labelledby={labelId}
                  aria-describedby={descId}
                  checked={checked}
                  disabled={isDisabled}
                  onChange={() => onToggleGate(gate)}
                  className="mt-0.5 h-4 w-4 shrink-0 accent-[#38bdf8]"
                />
                <div className="min-w-0 flex-1">
                  <div className="flex items-center justify-between gap-2">
                    <span id={labelId} className="text-xs font-semibold text-ink">
                      {meta.label}
                    </span>
                    {isDisabled ? (
                      <Lock className="h-3.5 w-3.5 shrink-0 text-muted" aria-hidden="true" />
                    ) : null}
                  </div>
                  <p id={descId} className="mt-0.5 text-[11.5px] text-muted">
                    {meta.description}
                  </p>
                  {disabledForJson ? (
                    <p className="mt-1 text-[11px] text-warn">{copy.gates.jsonDisabledHint}</p>
                  ) : disabledForSandbox ? (
                    <p className="mt-1 text-[11px] text-danger">{copy.gates.sandboxDisabledHint}</p>
                  ) : null}
                </div>
              </label>
            );
          })}
        </div>
        {gatesError ? <p className="text-xs text-danger">{gatesError}</p> : null}
      </fieldset>

      {executeSelected ? (
        <div className="min-w-0">
          <div className="flex items-center justify-between gap-2">
            <label htmlFor={`${idPrefix}-timeout`} className="block text-xs font-medium text-muted">
              {copy.verifyForm.timeoutLabel}
            </label>
            <span className="text-[11px] text-faint">{copy.verifyForm.timeoutHint}</span>
          </div>
          <input
            id={`${idPrefix}-timeout`}
            type="number"
            inputMode="numeric"
            min={1}
            max={900}
            step={1}
            autoComplete="off"
            placeholder={copy.verifyForm.timeoutPlaceholder}
            aria-invalid={timeoutError ? 'true' : undefined}
            className={cn(
              GLASS_INSET_CLASS,
              'mt-1.5 w-full px-3.5 py-2.5 font-mono text-xs tabular-nums text-ink placeholder:text-faint focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent',
            )}
            {...timeoutRegister}
          />
          {timeoutError ? <p className="mt-1.5 text-xs text-danger">{timeoutError}</p> : null}
        </div>
      ) : null}
    </div>
  );
}
