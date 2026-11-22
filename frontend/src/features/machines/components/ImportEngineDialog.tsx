import { zodResolver } from '@hookform/resolvers/zod';
import { AlertCircle, Upload, X } from 'lucide-react';
import { useEffect, useState } from 'react';
import { useForm } from 'react-hook-form';
import { useNavigate } from 'react-router-dom';
import { ApiError } from '@/lib/http';
import { uploadLocalEngine } from '../api';
import {
  CUSTOM_ARG_PLACEHOLDERS,
  ENGINE_PRESETS,
  type ImportEngineFormValues,
  importEngineFormSchema,
  parseCustomArgs,
  SUPPORTED_ENGINE_FORMATS,
  type SupportedEngineFormat,
} from '../schemas';

export interface ImportEngineDialogProps {
  open: boolean;
  onClose: () => void;
  onImported: () => Promise<void>;
}

type FormFieldName = keyof ImportEngineFormValues;

function mapValidationField(loc: Array<string | number>): FormFieldName | null {
  const last = loc[loc.length - 1];
  switch (last) {
    case 'name':
    case 'supportedFormats':
    case 'presetType':
    case 'executable':
    case 'files':
      return last;
    case 'customArgs':
      return 'customArgsText';
    default:
      return null;
  }
}

export function ImportEngineDialog({ open, onClose, onImported }: ImportEngineDialogProps) {
  const navigate = useNavigate();
  const [formError, setFormError] = useState<string | null>(null);

  const {
    register,
    handleSubmit,
    watch,
    setValue,
    setError,
    reset,
    formState: { errors, isSubmitting },
  } = useForm<ImportEngineFormValues>({
    resolver: zodResolver(importEngineFormSchema),
    defaultValues: {
      name: '',
      supportedFormats: [],
      presetType: 'llama_cpp',
      customArgsText: '',
      files: [],
      executable: '',
    },
  });

  const selectedFormats = watch('supportedFormats');
  const selectedPreset = watch('presetType');
  const selectedFiles = watch('files');

  useEffect(() => {
    if (!open) {
      return;
    }
    setFormError(null);
    reset({
      name: '',
      supportedFormats: [],
      presetType: 'llama_cpp',
      customArgsText: '',
      files: [],
      executable: '',
    });
  }, [open, reset]);

  useEffect(() => {
    if (!open) {
      return undefined;
    }
    const handleKeyDown = (event: KeyboardEvent) => {
      if (event.key === 'Escape' && !isSubmitting) {
        onClose();
      }
    };
    window.addEventListener('keydown', handleKeyDown);
    return () => {
      window.removeEventListener('keydown', handleKeyDown);
    };
  }, [open, onClose, isSubmitting]);

  if (!open) {
    return null;
  }

  const handleFormatToggle = (format: SupportedEngineFormat) => {
    const next = selectedFormats.includes(format)
      ? selectedFormats.filter((item) => item !== format)
      : [...selectedFormats, format];
    setValue('supportedFormats', next, { shouldValidate: true });
  };

  const handleFilesChange = (fileList: FileList | null) => {
    const nextFiles = fileList ? Array.from(fileList) : [];
    setValue('files', nextFiles, { shouldValidate: true });
    const currentExecutable = watch('executable');
    if (currentExecutable && !nextFiles.some((file) => file.name === currentExecutable)) {
      setValue('executable', '', { shouldValidate: false });
    }
  };

  const onSubmit = handleSubmit(async (values) => {
    setFormError(null);
    try {
      await uploadLocalEngine({
        name: values.name,
        supportedFormats: values.supportedFormats,
        presetType: values.presetType,
        executable: values.executable,
        customArgs: values.presetType === 'custom' ? parseCustomArgs(values.customArgsText) : [],
        files: values.files,
      });
      await onImported();
      onClose();
    } catch (error) {
      if (error instanceof ApiError) {
        if (error.status === 401) {
          navigate('/login', { replace: true });
          return;
        }
        if (error.status === 403) {
          setFormError(
            error.code === 'csrf_invalid'
              ? error.message
              : 'Non hai i permessi per importare un motore.',
          );
          return;
        }
        if (error.status === 409 && error.code === 'engine_already_installed') {
          setFormError(error.message);
          return;
        }
        if (error.status === 413) {
          setFormError('Il caricamento supera il limite massimo di 2 GiB.');
          return;
        }
        if (error.status === 422) {
          if (error.validationErrors) {
            let mappedAny = false;
            for (const item of error.validationErrors) {
              const field = mapValidationField(item.loc);
              if (field) {
                setError(field, { type: 'server', message: item.msg });
                mappedAny = true;
              }
            }
            if (!mappedAny) {
              setFormError(error.message);
            }
            return;
          }
          setFormError(error.message);
          return;
        }
        setFormError(error.message);
        return;
      }
      setFormError("Errore imprevisto durante l'importazione del motore.");
    }
  });

  return (
    <div
      className="fixed inset-0 z-50 flex items-center justify-center bg-black/70 p-4"
      role="presentation"
      onClick={(event) => {
        if (event.target === event.currentTarget && !isSubmitting) {
          onClose();
        }
      }}
    >
      <div
        role="dialog"
        aria-modal="true"
        aria-labelledby="import-engine-title"
        className="max-h-[90vh] w-full max-w-lg overflow-y-auto overscroll-contain rounded-2xl border border-borderSubtle bg-surface p-6 text-[#F8FAFC]"
      >
        <div className="mb-5 flex items-center justify-between gap-4">
          <h2
            id="import-engine-title"
            className="text-balance text-lg font-semibold tracking-tight text-[#F8FAFC]"
          >
            Import engine
          </h2>
          <button
            type="button"
            aria-label="Chiudi finestra"
            disabled={isSubmitting}
            onClick={onClose}
            className="rounded-lg border border-borderSubtle bg-elevated p-1.5 text-[#94A3B8] transition-colors hover:border-borderHover hover:text-[#F8FAFC] focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-primaryBright disabled:opacity-50"
          >
            <X className="h-4 w-4" aria-hidden="true" />
          </button>
        </div>

        <form onSubmit={(event) => void onSubmit(event)} noValidate className="space-y-4">
          {formError ? (
            <div
              role="alert"
              aria-live="polite"
              className="flex items-start gap-2 rounded-lg border border-statusDanger/40 bg-statusDanger/10 p-3 text-sm text-statusDanger"
            >
              <AlertCircle className="mt-0.5 h-4 w-4 shrink-0" aria-hidden="true" />
              <span>{formError}</span>
            </div>
          ) : null}

          <div>
            <label htmlFor="engine-name" className="block text-xs font-medium text-[#94A3B8]">
              Nome motore
            </label>
            <input
              id="engine-name"
              type="text"
              autoComplete="off"
              spellCheck={false}
              placeholder="es. llama-server…"
              aria-invalid={errors.name ? 'true' : undefined}
              className="mt-1.5 w-full rounded-lg border border-borderSubtle bg-elevated px-3 py-2 text-sm text-[#F8FAFC] placeholder:text-[#64748B] focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-primaryBright"
              {...register('name')}
            />
            {errors.name ? (
              <p className="mt-1 text-xs text-statusDanger">{errors.name.message}</p>
            ) : null}
          </div>

          <fieldset>
            <legend className="text-xs font-medium text-[#94A3B8]">Formati supportati</legend>
            <div className="mt-2 grid grid-cols-2 gap-2 sm:grid-cols-4">
              {SUPPORTED_ENGINE_FORMATS.map((format) => {
                const checked = selectedFormats.includes(format);
                return (
                  <label
                    key={format}
                    translate="no"
                    className={`flex cursor-pointer items-center gap-2 rounded-lg border px-3 py-2 text-xs font-medium transition-colors ${
                      checked
                        ? 'border-primaryBright bg-primary/15 text-[#F8FAFC]'
                        : 'border-borderSubtle bg-elevated text-[#94A3B8] hover:border-borderHover hover:text-[#F8FAFC]'
                    }`}
                  >
                    <input
                      type="checkbox"
                      checked={checked}
                      onChange={() => handleFormatToggle(format)}
                      className="h-3.5 w-3.5 rounded border-borderSubtle bg-canvas text-primary focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-primaryBright"
                    />
                    <span>{format}</span>
                  </label>
                );
              })}
            </div>
            {errors.supportedFormats ? (
              <p className="mt-1 text-xs text-statusDanger">{errors.supportedFormats.message}</p>
            ) : null}
          </fieldset>

          <div>
            <label htmlFor="engine-preset" className="block text-xs font-medium text-[#94A3B8]">
              Preset
            </label>
            <select
              id="engine-preset"
              translate="no"
              className="mt-1.5 w-full rounded-lg border border-borderSubtle bg-elevated px-3 py-2 text-sm text-[#F8FAFC] focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-primaryBright"
              {...register('presetType')}
            >
              {ENGINE_PRESETS.map((preset) => (
                <option key={preset} value={preset} className="bg-elevated text-[#F8FAFC]">
                  {preset}
                </option>
              ))}
            </select>
            {errors.presetType ? (
              <p className="mt-1 text-xs text-statusDanger">{errors.presetType.message}</p>
            ) : null}
          </div>

          {selectedPreset === 'custom' ? (
            <div>
              <label
                htmlFor="engine-custom-args"
                className="block text-xs font-medium text-[#94A3B8]"
              >
                Argomenti di avvio
              </label>
              <input
                id="engine-custom-args"
                type="text"
                autoComplete="off"
                spellCheck={false}
                placeholder="--model {model_path} --port {port} --n-gpu-layers {gpu_layers} --ctx-size {ctx_size}…"
                aria-invalid={errors.customArgsText ? 'true' : undefined}
                className="mt-1.5 w-full rounded-lg border border-borderSubtle bg-elevated px-3 py-2 font-mono text-xs text-[#F8FAFC] placeholder:text-[#64748B] focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-primaryBright"
                {...register('customArgsText')}
              />
              <p className="mt-1.5 text-xs text-[#64748B]">
                Segnaposto supportati:{' '}
                {CUSTOM_ARG_PLACEHOLDERS.map((placeholder, index) => (
                  <span key={placeholder}>
                    {index > 0 ? ' ' : null}
                    <code translate="no" className="font-mono text-[#94A3B8]">
                      {placeholder}
                    </code>
                  </span>
                ))}
              </p>
              {errors.customArgsText ? (
                <p className="mt-1 text-xs text-statusDanger">{errors.customArgsText.message}</p>
              ) : null}
            </div>
          ) : null}

          <div>
            <label htmlFor="engine-files" className="block text-xs font-medium text-[#94A3B8]">
              File del motore (eseguibile e librerie)
            </label>
            <input
              id="engine-files"
              name="files"
              type="file"
              multiple
              onChange={(event) => handleFilesChange(event.target.files)}
              className="mt-1.5 block w-full cursor-pointer rounded-lg border border-borderSubtle bg-elevated px-3 py-2 text-xs text-[#94A3B8] file:mr-3 file:cursor-pointer file:rounded-md file:border-0 file:bg-primary/20 file:px-2.5 file:py-1 file:text-xs file:font-medium file:text-primaryBright hover:border-borderHover focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-primaryBright"
            />
            {selectedFiles.length > 0 ? (
              <p className="mt-1.5 text-xs tabular-nums text-[#94A3B8]">
                {selectedFiles.length}{' '}
                {selectedFiles.length === 1 ? 'file selezionato' : 'file selezionati'}
              </p>
            ) : null}
            {errors.files ? (
              <p className="mt-1 text-xs text-statusDanger">{errors.files.message}</p>
            ) : null}
          </div>

          <div>
            <label
              htmlFor="engine-executable"
              className="block text-xs font-medium text-[#94A3B8]"
            >
              File eseguibile
            </label>
            <select
              id="engine-executable"
              disabled={selectedFiles.length === 0}
              aria-invalid={errors.executable ? 'true' : undefined}
              className="mt-1.5 w-full rounded-lg border border-borderSubtle bg-elevated px-3 py-2 text-sm text-[#F8FAFC] focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-primaryBright disabled:opacity-50"
              {...register('executable')}
            >
              <option value="" className="bg-elevated text-[#94A3B8]">
                {selectedFiles.length === 0
                  ? 'Carica prima i file del motore…'
                  : "Seleziona l'eseguibile…"}
              </option>
              {selectedFiles.map((file) => (
                <option
                  key={file.name}
                  value={file.name}
                  className="bg-elevated text-[#F8FAFC]"
                >
                  {file.name}
                </option>
              ))}
            </select>
            {errors.executable ? (
              <p className="mt-1 text-xs text-statusDanger">{errors.executable.message}</p>
            ) : null}
          </div>

          <div className="flex items-center justify-end gap-2 pt-2">
            <button
              type="button"
              disabled={isSubmitting}
              onClick={onClose}
              className="rounded-lg border border-borderSubtle bg-elevated px-3.5 py-2 text-xs font-medium text-[#F8FAFC] transition-colors hover:border-borderHover focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-primaryBright disabled:opacity-50"
            >
              Annulla
            </button>
            <button
              type="submit"
              disabled={isSubmitting}
              className="inline-flex items-center gap-1.5 rounded-lg bg-primary px-4 py-2 text-xs font-medium text-white transition-colors hover:bg-primaryBright focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-primaryBright disabled:opacity-50"
            >
              <Upload className="h-3.5 w-3.5" aria-hidden="true" />
              <span>{isSubmitting ? 'Importazione…' : 'Importa'}</span>
            </button>
          </div>
        </form>
      </div>
    </div>
  );
}
