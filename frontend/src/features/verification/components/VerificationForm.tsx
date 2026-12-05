import { zodResolver } from '@hookform/resolvers/zod';
import { AlertCircle, Play } from 'lucide-react';
import { useEffect, useMemo } from 'react';
import { useController, useForm } from 'react-hook-form';
import { GLASS_INSET_CLASS, GLASS_PANEL_CLASS } from '@/components/ui/GlassPanel';
import type { Machine } from '@/features/machines/schemas';
import type { ValidationErrorItem } from '@/lib/http';
import { useLanguage } from '@/lib/i18n';
import { cn } from '@/lib/utils';
import type { VerificationDomainError } from '../hooks/useSandboxStatus';
import { getVerificationCopy } from '../i18n';
import {
  createVerificationFormSchema,
  orderGates,
  type VerificationCreate,
  type VerificationFormValues,
  type VerificationGate,
  verificationLanguageSchema,
} from '../schemas';
import { GateControlsSection } from './GateControlsSection';

export interface VerificationFormProps {
  machines: Machine[];
  machinesAvailable: boolean;
  selectedMachineId: string;
  onMachineChange: (machineId: string) => void;
  sandboxGatesAllowed: boolean;
  isSubmitting: boolean;
  isJobRunning: boolean;
  submitError: VerificationDomainError | null;
  validationErrors: ValidationErrorItem[];
  onSubmitVerification: (payload: VerificationCreate) => Promise<void>;
}

const KNOWN_FIELDS: readonly (keyof VerificationFormValues)[] = [
  'machineId',
  'language',
  'gates',
  'timeoutSeconds',
  'code',
];

function mapServerField(loc: Array<string | number>): keyof VerificationFormValues | null {
  const leaf = String(loc[loc.length - 1] ?? '');
  return KNOWN_FIELDS.find((field) => field === leaf) ?? null;
}

export function VerificationForm({
  machines,
  machinesAvailable,
  selectedMachineId,
  onMachineChange,
  sandboxGatesAllowed,
  isSubmitting,
  isJobRunning,
  submitError,
  validationErrors,
  onSubmitVerification,
}: VerificationFormProps) {
  const { language } = useLanguage();
  const copy = useMemo(() => getVerificationCopy(language), [language]);
  const schema = useMemo(() => createVerificationFormSchema(copy), [copy]);

  const {
    control,
    register,
    handleSubmit,
    watch,
    setValue,
    setError,
    formState: { errors },
  } = useForm<VerificationFormValues>({
    resolver: zodResolver(schema),
    defaultValues: {
      machineId: selectedMachineId,
      language: 'python',
      gates: ['syntax'],
      timeoutSeconds: 60,
      code: '',
    },
  });

  const { field: gatesField } = useController({ name: 'gates', control });
  const currentLanguage = watch('language');
  const currentCode = watch('code');

  useEffect(() => {
    setValue('machineId', selectedMachineId, { shouldValidate: false });
  }, [selectedMachineId, setValue]);

  useEffect(() => {
    const allowed = gatesField.value.filter((gate) => {
      if (gate === 'syntax') {
        return true;
      }
      return sandboxGatesAllowed && currentLanguage === 'python';
    });
    if (allowed.length !== gatesField.value.length) {
      gatesField.onChange(allowed.length > 0 ? allowed : ['syntax']);
    }
  }, [sandboxGatesAllowed, currentLanguage, gatesField]);

  useEffect(() => {
    for (const item of validationErrors) {
      const target = mapServerField(item.loc);
      if (target) {
        setError(target, { type: 'server', message: item.msg });
      }
    }
  }, [validationErrors, setError]);

  const handleToggleGate = (gate: VerificationGate) => {
    const current = gatesField.value;
    const exists = current.includes(gate);
    const next = exists ? current.filter((item) => item !== gate) : [...current, gate];
    gatesField.onChange(orderGates(next));
  };

  const machineRegister = register('machineId', {
    onChange: (event: React.ChangeEvent<HTMLSelectElement>) => {
      onMachineChange(event.target.value);
    },
  });

  const languageRegister = register('language', {
    onChange: (event: React.ChangeEvent<HTMLSelectElement>) => {
      const parsed = verificationLanguageSchema.safeParse(event.target.value);
      if (parsed.success && parsed.data === 'json') {
        gatesField.onChange(['syntax']);
      }
    },
  });

  const onSubmit = handleSubmit(async (values) => {
    const allowedGates = orderGates(
      values.gates.filter((gate) =>
        gate === 'syntax' ? true : sandboxGatesAllowed && values.language === 'python',
      ),
    );
    const payload: VerificationCreate = {
      language: values.language,
      code: values.code,
      gates: allowedGates,
    };
    if (allowedGates.includes('execute')) {
      payload.timeoutSeconds = values.timeoutSeconds;
    }
    if (machinesAvailable && values.machineId.trim().length > 0) {
      payload.machineId = values.machineId.trim();
    }
    await onSubmitVerification(payload);
  });

  const isBusy = isSubmitting || isJobRunning;

  return (
    <form
      onSubmit={(event) => void onSubmit(event)}
      noValidate
      className={cn(GLASS_PANEL_CLASS, 'space-y-5 p-6')}
    >
      <div>
        <h2 className="text-[17px] font-semibold tracking-tight text-ink">
          {copy.verifyForm.heading}
        </h2>
        <p className="mt-0.5 text-xs text-muted">{copy.verifyForm.subtitle}</p>
      </div>

      {machinesAvailable ? (
        <div className="min-w-0">
          <label htmlFor="verify-machine" className="block text-xs font-medium text-muted">
            {copy.machineLabel}
          </label>
          <select
            id="verify-machine"
            className={cn(
              GLASS_INSET_CLASS,
              'mt-1.5 w-full px-3.5 py-2.5 text-xs text-ink focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent',
            )}
            style={{ backgroundColor: '#0e0f12', color: '#f4f4f5' }}
            {...machineRegister}
          >
            {machines.map((machine) => (
              <option key={machine.id} value={machine.id}>
                {machine.isLocal ? copy.localMachineOption : machine.name}
              </option>
            ))}
          </select>
        </div>
      ) : null}

      <GateControlsSection
        idPrefix="verify"
        copy={copy}
        languageValue={currentLanguage}
        languageRegister={languageRegister}
        selectedGates={gatesField.value}
        onToggleGate={handleToggleGate}
        sandboxGatesAllowed={sandboxGatesAllowed}
        gatesError={errors.gates?.message}
        timeoutRegister={register('timeoutSeconds')}
        timeoutError={errors.timeoutSeconds?.message}
      />

      <div className="min-w-0">
        <div className="flex items-center justify-between gap-2">
          <label htmlFor="verify-code" className="block text-xs font-medium text-muted">
            {copy.verifyForm.codeLabel}
          </label>
          <span className="font-mono text-[11px] tabular-nums text-faint">
            {currentCode.length} / 20000 {copy.verifyForm.charCountSuffix}
          </span>
        </div>
        <textarea
          id="verify-code"
          rows={9}
          autoComplete="off"
          spellCheck={false}
          placeholder={copy.verifyForm.codePlaceholder}
          aria-invalid={errors.code ? 'true' : undefined}
          className={cn(
            GLASS_INSET_CLASS,
            'mt-1.5 w-full resize-y px-3.5 py-2.5 font-mono text-xs text-ink placeholder:text-faint focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent',
          )}
          {...register('code')}
        />
        {errors.code ? <p className="mt-1.5 text-xs text-danger">{errors.code.message}</p> : null}
      </div>

      {submitError ? (
        <div
          role="alert"
          aria-live="polite"
          className="flex items-start gap-2 rounded-[14px] border border-bannerErrorBorder bg-bannerErrorBg p-3.5 text-xs text-bannerErrorTitle"
        >
          <AlertCircle className="mt-0.5 h-4 w-4 shrink-0 text-danger" aria-hidden="true" />
          <div className="min-w-0 space-y-1">
            <p className="font-medium text-ink">{submitError.message}</p>
            {submitError.code ? (
              <p className="font-mono text-[11px] text-bannerErrorTitle">
                {copy.verifyForm.errorCodeLabel}:{' '}
                <code translate="no">{submitError.code}</code>
              </p>
            ) : null}
            {submitError.serverMessage && submitError.serverMessage !== submitError.message ? (
              <p className="break-words text-bannerErrorTitle">{submitError.serverMessage}</p>
            ) : null}
          </div>
        </div>
      ) : null}

      <button
        type="submit"
        disabled={isBusy}
        className="inline-flex w-full items-center justify-center gap-2 rounded-[14px] bg-accent px-4 py-3 text-xs font-semibold text-page transition-opacity hover:opacity-90 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent disabled:cursor-not-allowed disabled:opacity-50"
      >
        <Play className="h-3.5 w-3.5" aria-hidden="true" />
        <span>{isSubmitting ? copy.verifyForm.submittingButton : copy.verifyForm.submitButton}</span>
      </button>
    </form>
  );
}
