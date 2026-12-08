import { useMemo, useState } from 'react';
import { z } from 'zod';
import { mapDomainErrorMessage, useT } from '@/lib/i18n';
import { cn } from '@/lib/utils';
import { putHooks } from '../api';
import { utf8Bytes } from '../nodeConfig';
import type { HooksDoc } from '../schemas';

export const HOOK_EVENTS = [
  'project.open',
  'run.before_start',
  'before_tool_call',
  'after_tool_result',
  'before_settle',
  'node.completed',
  'run.finished',
] as const;

const MAX_HOOKS = 50;
const MAX_HOOKS_BYTES = 65_536;
const MAX_INJECT_BYTES = 8_192;
const MAX_ARGS_BYTES = 4_096;

const EXAMPLE_HOOK = {
  event: 'run.before_start',
  type: 'plugin',
  plugin: 'control-files',
  tool: 'grep_control',
  arguments: { pattern: 'mcp', max: 20 },
} as const;

const eventSchema = z.enum(HOOK_EVENTS);

const promptHookSchema = z
  .object({
    event: eventSchema,
    type: z.literal('prompt'),
    text: z.string().refine((v) => utf8Bytes(v) <= MAX_INJECT_BYTES),
  })
  .strict();

const pluginHookSchema = z
  .object({
    event: eventSchema,
    type: z.literal('plugin'),
    plugin: z.string().min(1).max(100),
    tool: z.string().min(1).max(100),
    arguments: z
      .record(z.unknown())
      .optional()
      .refine((v) => v === undefined || utf8Bytes(JSON.stringify(v)) <= MAX_ARGS_BYTES),
  })
  .strict();

const commandHookSchema = z
  .object({
    event: eventSchema,
    type: z.literal('command'),
    command: z.array(z.string().min(1)).min(1),
    timeout: z.number().gt(0).lte(60).optional(),
  })
  .strict();

const hooksDocValidationSchema = z
  .object({
    hooks: z.array(z.discriminatedUnion('type', [promptHookSchema, pluginHookSchema, commandHookSchema])).max(MAX_HOOKS),
  })
  .strict();

interface ParsedHooks {
  doc: HooksDoc | null;
  error: string | null;
  hasCommand: boolean;
}

const BUTTON =
  'inline-flex h-9 items-center rounded-control px-4 text-xs font-semibold hover:opacity-90 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent disabled:opacity-50';
const SECONDARY = `${BUTTON} border border-white/20 bg-white/10 text-ink`;
const FIELD =
  'quant-glass-inset mt-1.5 w-full px-3.5 py-2.5 font-mono text-xs text-ink focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent';

export interface HooksEditorProps {
  projectId: string;
  initialHooks: HooksDoc | null;
}

export function HooksEditor({ projectId, initialHooks }: HooksEditorProps) {
  const t = useT();
  const s = t.studio.settings;
  const initialText = JSON.stringify(initialHooks ?? { hooks: [] }, null, 2);
  const [savedText, setSavedText] = useState(initialText);
  const [text, setText] = useState(initialText);
  const [saving, setSaving] = useState(false);
  const [apiNotice, setApiNotice] = useState<{ ok: boolean; text: string } | null>(null);

  const parsed = useMemo<ParsedHooks>(() => {
    if (utf8Bytes(text) > MAX_HOOKS_BYTES) {
      return { doc: null, error: s.hooksInvalidSize, hasCommand: false };
    }
    let raw: unknown;
    try {
      raw = JSON.parse(text);
    } catch {
      return { doc: null, error: s.hooksInvalidJson, hasCommand: false };
    }
    const result = hooksDocValidationSchema.safeParse(raw);
    if (!result.success) {
      return { doc: null, error: s.hooksInvalidSchema, hasCommand: false };
    }
    const hasCommand = result.data.hooks.some((h) => h.type === 'command');
    return { doc: result.data, error: null, hasCommand };
  }, [text, s.hooksInvalidJson, s.hooksInvalidSchema, s.hooksInvalidSize]);

  const dirty = text !== savedText;

  function insertExample() {
    setApiNotice(null);
    const currentHooks = parsed.doc ? parsed.doc.hooks : [];
    const nextDoc: HooksDoc = { hooks: [...currentHooks, { ...EXAMPLE_HOOK }] };
    setText(JSON.stringify(nextDoc, null, 2));
  }

  async function save() {
    if (!parsed.doc) return;
    setSaving(true);
    setApiNotice(null);
    try {
      const saved = await putHooks(projectId, parsed.doc);
      const formatted = JSON.stringify(saved, null, 2);
      setSavedText(formatted);
      setText(formatted);
      setApiNotice({ ok: true, text: s.hooksSaved });
    } catch (error) {
      setApiNotice({ ok: false, text: mapDomainErrorMessage(error, t, s.hooksSaveError) });
    } finally {
      setSaving(false);
    }
  }

  return (
    <div className="mt-8 space-y-3 border-t border-white/10 pt-6">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <h2 className="text-[11px] font-semibold uppercase tracking-wider text-accent">
          {s.hooksHeading} <span className="font-normal normal-case text-muted">{s.hooksHelp}</span>
        </h2>
        {parsed.doc ? (
          <span className="text-xs tabular-nums text-muted">
            {s.hooksCount.replace('{count}', String(parsed.doc.hooks.length))}
          </span>
        ) : null}
      </div>

      {initialHooks === null ? (
        <p role="alert" className="text-xs text-danger">
          {s.hooksError}
        </p>
      ) : null}

      <div className="flex flex-wrap items-center justify-between gap-2 rounded-2xl border border-white/10 bg-white/5 px-3 py-2 text-xs">
        <p className="text-muted">{s.hooksExampleDesc}</p>
        <button type="button" onClick={insertExample} className={SECONDARY}>
          {s.hooksInsertExample}
        </button>
      </div>

      <div>
        <label htmlFor="studio-hooks-json" className="text-xs text-muted">
          {s.hooksEditorLabel}
        </label>
        <textarea
          id="studio-hooks-json"
          name="hooksJson"
          rows={9}
          spellCheck={false}
          value={text}
          aria-invalid={parsed.error ? 'true' : undefined}
          aria-describedby={
            [
              'studio-hooks-secrets-note',
              parsed.error ? 'studio-hooks-error' : null,
              parsed.hasCommand ? 'studio-hooks-command-warning' : null,
            ]
              .filter(Boolean)
              .join(' ')
          }
          onChange={(e) => {
            setText(e.target.value);
            setApiNotice(null);
          }}
          className={cn(FIELD, 'leading-relaxed', parsed.error && 'border-rose-400')}
        />
        <p id="studio-hooks-secrets-note" className="mt-1.5 text-xs text-muted">
          {s.hooksSecretsWarning}
        </p>
      </div>

      {parsed.error ? (
        <p id="studio-hooks-error" role="alert" className="text-xs text-danger">
          {parsed.error}
        </p>
      ) : null}

      {parsed.hasCommand ? (
        <p id="studio-hooks-command-warning" className="rounded-2xl border border-amber-300/70 px-3 py-2 text-xs text-amber-300">
          {s.hooksCommandWarning}
        </p>
      ) : null}

      {apiNotice ? (
        <p role={apiNotice.ok ? 'status' : 'alert'} className={cn('text-xs', apiNotice.ok ? 'text-emerald-300' : 'text-danger')}>
          {apiNotice.text}
        </p>
      ) : null}

      <div className="flex items-center gap-2">
        <button type="button" disabled={saving || !parsed.doc || !dirty} onClick={() => void save()} className={`${BUTTON} bg-accent text-page`}>
          {saving ? s.saving : s.hooksSave}
        </button>
      </div>
    </div>
  );
}
