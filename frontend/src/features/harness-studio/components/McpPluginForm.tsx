import { zodResolver } from '@hookform/resolvers/zod';
import { useMemo, useState } from 'react';
import { useFieldArray, useForm } from 'react-hook-form';
import { registerMcpPlugin } from '../api';
import { mapDomainErrorMessage, useT } from '@/lib/i18n';
import { ApiError } from '@/lib/http';
import { buildMcpSchema, CAPABILITIES, EMPTY_FORM, isHost, isSecretName, type McpFormValues, toPayload } from '../mcpPluginForm';
import type { Plugin } from '../schemas';

const BUTTON =
  'inline-flex h-9 items-center rounded-control px-4 text-xs font-semibold hover:opacity-90 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent disabled:opacity-50';
const SECONDARY = `${BUTTON} border border-white/20 bg-white/10 text-ink`;
const FIELD =
  'quant-glass-inset mt-1.5 w-full px-3.5 py-2.5 text-xs text-ink placeholder:text-faint focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent';
const LABEL = 'block text-[11px] font-semibold uppercase tracking-wider text-accent';
const HELP = 'font-normal normal-case text-muted';
const FOCUS = 'focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent';

function ChipList({ items, onChange, validate, invalid, inputLabel, addLabel, removeLabel }: {
  items: string[];
  onChange: (next: string[]) => void;
  validate: (v: string) => boolean;
  invalid: string;
  inputLabel: string;
  addLabel: string;
  removeLabel: (v: string) => string;
}) {
  const [draft, setDraft] = useState('');
  const [error, setError] = useState(false);
  function add() {
    const v = draft.trim();
    if (!v) return;
    if (!validate(v)) return setError(true);
    setError(false);
    setDraft('');
    if (!items.includes(v)) onChange([...items, v]);
  }
  return (
    <div>
      <ul className="mt-1.5 flex flex-wrap gap-2">
        {items.map((item) => (
          <li key={item} className="quant-glass-inset flex items-center gap-2 px-3 py-1.5 font-mono text-xs text-ink">
            {item}
            <button type="button" aria-label={removeLabel(item)} onClick={() => onChange(items.filter((i) => i !== item))} className={`text-muted hover:text-ink ${FOCUS}`}>
              ×
            </button>
          </li>
        ))}
      </ul>
      <div className="mt-2 flex gap-2">
        <input
          aria-label={inputLabel}
          value={draft}
          onChange={(e) => setDraft(e.target.value)}
          onKeyDown={(e) => {
            if (e.key !== 'Enter') return;
            e.preventDefault();
            add();
          }}
          className={`quant-glass-inset w-full px-3 py-2 font-mono text-xs text-ink ${FOCUS}`}
        />
        <button type="button" onClick={add} className={SECONDARY}>
          {addLabel}
        </button>
      </div>
      {error ? <p className="mt-1 text-[11px] text-danger">{invalid}</p> : null}
    </div>
  );
}

function Switch({ label, checked, onChange }: { label: string; checked: boolean; onChange: (v: boolean) => void }) {
  return (
    <div className="quant-glass-inset flex items-center justify-between px-3.5 py-2.5 text-xs text-ink">
      {label}
      <button
        type="button"
        role="switch"
        aria-checked={checked}
        aria-label={label}
        onClick={() => onChange(!checked)}
        className={`h-5 w-10 rounded-full p-0.5 transition ${checked ? 'bg-accent' : 'bg-white/20'} ${FOCUS}`}
      >
        <span className={`block h-4 w-4 rounded-full bg-white transition ${checked ? 'translate-x-5' : ''}`} />
      </button>
    </div>
  );
}

export function McpPluginForm({ onAdded, onCancel }: { onAdded: (p: Plugin) => void; onCancel: () => void }) {
  const t = useT();
  const a = t.studio.settings.addPlugin;
  const [submitError, setSubmitError] = useState<string | null>(null);
  const schema = useMemo(() => buildMcpSchema(a), [a]);
  const {
    register,
    control,
    handleSubmit,
    watch,
    setValue,
    formState: { errors, isSubmitting },
  } = useForm<McpFormValues>({ resolver: zodResolver(schema), defaultValues: EMPTY_FORM });
  const command = useFieldArray({ control, name: 'command' });
  const tools = useFieldArray({ control, name: 'tools' });
  const v = watch();
  const fill = (s: string, vars: Record<string, string | number>) => Object.entries(vars).reduce((acc, [k, x]) => acc.replace(`{${k}}`, String(x)), s);
  // RHF puts a list-level error under `root` (or at the list itself).
  const listError = (e: unknown) => (e as { root?: { message?: string }; message?: string } | undefined);
  const commandError = listError(errors.command)?.root?.message ?? listError(errors.command)?.message;
  const toolsError = listError(errors.tools)?.root?.message ?? listError(errors.tools)?.message;

  const submit = handleSubmit(async (values) => {
    setSubmitError(null);
    try {
      onAdded(await registerMcpPlugin(toPayload(values)));
    } catch (error) {
      const known = error instanceof ApiError ? (a.errors as Record<string, string>)[error.code] : undefined;
      setSubmitError(known ?? mapDomainErrorMessage(error, t, a.genericError));
    }
  });

  return (
    <form onSubmit={(e) => void submit(e)} noValidate className="mt-4 space-y-5">
      <h3 className="text-sm font-semibold text-ink">{a.formTitle}</h3>
      <div className="grid gap-4 sm:grid-cols-[1fr_1fr_8rem]">
        <div>
          <label htmlFor="mcp-id" className={LABEL}>{a.idLabel}</label>
          <input id="mcp-id" autoComplete="off" {...register('id')} aria-invalid={errors.id ? true : undefined} className={FIELD} />
          {errors.id ? <p className="mt-1 text-[11px] text-danger">{errors.id.message}</p> : <p className="mt-1 text-[11px] text-muted">{a.idHint}</p>}
        </div>
        <div>
          <label htmlFor="mcp-name" className={LABEL}>{a.nameLabel}</label>
          <input id="mcp-name" autoComplete="off" {...register('name')} aria-invalid={errors.name ? true : undefined} className={FIELD} />
          {errors.name ? <p className="mt-1 text-[11px] text-danger">{errors.name.message}</p> : null}
        </div>
        <div>
          <label htmlFor="mcp-version" className={LABEL}>{a.versionLabel}</label>
          <input id="mcp-version" autoComplete="off" {...register('version')} aria-invalid={errors.version ? true : undefined} className={FIELD} />
          {errors.version ? <p className="mt-1 text-[11px] text-danger">{errors.version.message}</p> : null}
        </div>
      </div>

      <div>
        <p className={LABEL}>{a.commandLabel} <span className={HELP}>({a.commandHelp})</span></p>
        <ul className="space-y-2">
          {command.fields.map((f, i) => (
            <li key={f.id} className="flex gap-2">
              <input
                aria-label={fill(a.commandArgument, { n: i + 1 })}
                autoComplete="off"
                {...register(`command.${i}.value`)}
                className={`${FIELD} font-mono`}
              />
              <button type="button" aria-label={fill(a.removeArgument, { n: i + 1 })} onClick={() => command.remove(i)} disabled={command.fields.length === 1} className={`${SECONDARY} mt-1.5`}>
                ×
              </button>
            </li>
          ))}
        </ul>
        <button type="button" onClick={() => command.append({ value: '' })} disabled={command.fields.length >= 20} className={`${SECONDARY} mt-2 w-full justify-center`}>
          {a.addArgument}
        </button>
        {commandError ? <p className="mt-1 text-[11px] text-danger">{commandError}</p> : null}
      </div>

      <fieldset>
        <legend className={LABEL}>{a.capabilitiesLabel}</legend>
        <div className="mt-1.5 flex flex-wrap gap-2">
          {CAPABILITIES.map((c) => (
            <label key={c} className="quant-glass-inset flex items-center gap-2 px-3 py-1.5 text-xs text-ink">
              <input type="checkbox" value={c} {...register('capabilities')} className={FOCUS} />
              {c}
            </label>
          ))}
        </div>
      </fieldset>

      <div className="grid gap-5 sm:grid-cols-2">
        <div>
          <p className={LABEL}>{a.secretsLabel} <span className={HELP}>({a.secretsHelp})</span></p>
          <ChipList
            items={v.secrets}
            onChange={(next) => setValue('secrets', next)}
            validate={isSecretName}
            invalid={a.secretInvalid}
            inputLabel={a.newSecret}
            addLabel={a.addSecret}
            removeLabel={(x) => fill(a.remove, { value: x })}
          />
          <p className="mt-2 text-[11px] text-muted">{a.secretsNote}</p>
        </div>
        <div>
          <p className={LABEL}>{a.hostsHeading} <span className={HELP}>({a.hostsHelp})</span></p>
          <ChipList
            items={v.hosts}
            onChange={(next) => setValue('hosts', next)}
            validate={isHost}
            invalid={a.hostInvalid}
            inputLabel={a.newHost}
            addLabel={a.addHost}
            removeLabel={(x) => fill(a.remove, { value: x })}
          />
        </div>
      </div>

      <div>
        <p className={LABEL}>{a.permissionsLabel} <span className={HELP}>({a.permissionsHelp})</span></p>
        <div className="mt-1.5 space-y-2">
          <Switch label={a.writesData} checked={v.writes} onChange={(x) => setValue('writes', x)} />
          <Switch label={a.destructiveActions} checked={v.destructive} onChange={(x) => setValue('destructive', x)} />
        </div>
      </div>

      <div>
        <p className={LABEL}>{a.toolsHeading} <span className={HELP}>({a.toolsHelp})</span></p>
        <ul className="mt-1.5 space-y-2">
          {tools.fields.map((f, i) => {
            const n = i + 1;
            return (
              <li key={f.id} className="quant-glass-inset space-y-2 p-3">
                <div className="grid gap-2 sm:grid-cols-3">
                  <input aria-label={fill(a.toolId, { n })} autoComplete="off" {...register(`tools.${i}.id`)} className={`${FIELD} mt-0 font-mono`} />
                  <input aria-label={fill(a.toolTitle, { n })} autoComplete="off" {...register(`tools.${i}.title`)} className={`${FIELD} mt-0`} />
                  <input aria-label={fill(a.toolCategory, { n })} autoComplete="off" {...register(`tools.${i}.category`)} className={`${FIELD} mt-0`} />
                </div>
                <div className="flex items-center gap-4 text-xs text-ink">
                  <label className="flex items-center gap-2">
                    <input type="checkbox" aria-label={fill(a.toolWritesLabel, { n })} {...register(`tools.${i}.writes`)} className={FOCUS} />
                    {a.toolWrites}
                  </label>
                  <label className="flex items-center gap-2">
                    <input type="checkbox" aria-label={fill(a.toolDestructiveLabel, { n })} {...register(`tools.${i}.destructive`)} className={FOCUS} />
                    {a.toolDestructive}
                  </label>
                  <button type="button" aria-label={fill(a.removeTool, { n })} onClick={() => tools.remove(i)} className={`ml-auto text-rose-400 hover:underline ${FOCUS}`}>
                    ×
                  </button>
                </div>
              </li>
            );
          })}
        </ul>
        <button type="button" onClick={() => tools.append({ id: '', title: '', category: '', writes: false, destructive: false })} className={`${SECONDARY} mt-2 w-full justify-center`}>
          {a.addTool}
        </button>
        {toolsError ? <p className="mt-1 text-[11px] text-danger">{toolsError}</p> : null}
      </div>

      <div className="rounded-2xl border border-amber-300/70 px-4 py-3 text-xs">
        <p className="font-semibold text-amber-300">{a.sandboxTitle}</p>
        <p className="mt-1 text-muted">{a.sandboxBody}</p>
      </div>
      {submitError ? (
        <div role="alert" className="rounded-2xl border border-rose-400/70 px-4 py-3 text-xs text-rose-300">
          {submitError}
        </div>
      ) : null}
      <div className="flex justify-end gap-2">
        <button type="button" onClick={onCancel} className={SECONDARY}>{a.cancel}</button>
        <button type="submit" disabled={isSubmitting} className={`${BUTTON} bg-accent text-page`}>
          {isSubmitting ? a.submitting : a.submit}
        </button>
      </div>
    </form>
  );
}
