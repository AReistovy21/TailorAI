import { useEffect, useId, useRef, useState } from 'react';
import { GLASS_PANEL_CLASS } from '@/components/ui/GlassPanel';
import { mapDomainErrorMessage, useT } from '@/lib/i18n';
import { cn } from '@/lib/utils';
import { updateProject } from '../api';
import {
  activePreset,
  defaultMode,
  diffFromDefaults,
  effectiveModes,
  MODES,
  type Mode,
  type Preset,
  presetModes,
  type ToolKind,
  toolKind,
  type Tools,
} from '../permissions';
import type { Plugin, Project } from '../schemas';
import { ConfirmDialog } from './ConfirmDialog';

const FOCUSABLE = 'button:not([disabled])';
const BUTTON =
  'inline-flex h-9 items-center rounded-control px-4 text-xs font-semibold hover:opacity-90 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent disabled:opacity-50';
const GROUPS: ToolKind[] = ['read', 'write', 'destructive'];
const GROUP_COLOR: Record<ToolKind, string> = { read: 'text-emerald-300', write: 'text-amber-300', destructive: 'text-rose-300' };
// Selected = tinted translucent glass; unselected = clear glass. Selected is also bold, so colour is not the only signal.
const SELECTED: Record<Mode, string> = {
  allow: 'border-emerald-300/70 bg-gradient-to-b from-emerald-400/30 to-emerald-500/10 font-bold text-emerald-200',
  ask: 'border-amber-300/70 bg-gradient-to-b from-amber-400/30 to-amber-500/10 font-bold text-amber-200',
  deny: 'border-rose-300/70 bg-gradient-to-b from-rose-400/30 to-rose-500/10 font-bold text-rose-200',
};
const UNSELECTED = 'border-white/15 bg-white/5 text-muted';

export interface PluginPermissionsDialogProps {
  project: Project;
  plugin: Plugin;
  onClose: () => void;
  onSaved: (project: Project) => void;
}

export function PluginPermissionsDialog({ project, plugin, onClose, onSaved }: PluginPermissionsDialogProps) {
  const t = useT();
  const p = t.studio.settings.permissions;
  const titleId = useId();
  const descId = useId();
  const dialogRef = useRef<HTMLDivElement | null>(null);
  const nodes = plugin.nodes;
  const saved = effectiveModes(nodes, project.plugins.find((r) => r.pluginId === plugin.pluginId)?.tools ?? {});
  const [modes, setModes] = useState<Tools>(saved);
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const dirty = nodes.some((n) => modes[n.id] !== saved[n.id]);
  const [confirming, setConfirming] = useState(false);
  const requestClose = () => {
    if (dirty) setConfirming(true);
    else onClose();
  };
  const closeRef = useRef(requestClose);
  closeRef.current = requestClose;
  const confirmingRef = useRef(false);
  confirmingRef.current = confirming;

  useEffect(() => {
    const previous = document.activeElement instanceof HTMLElement ? document.activeElement : null;
    dialogRef.current?.querySelector<HTMLElement>('[tabindex="0"]')?.focus();
    const onKey = (event: KeyboardEvent) => {
      if (confirmingRef.current) return; // the confirm dialog owns Esc and Tab
      if (event.key === 'Escape') {
        event.preventDefault();
        closeRef.current();
        return;
      }
      if (event.key !== 'Tab' || !dialogRef.current) return;
      const items = Array.from(dialogRef.current.querySelectorAll<HTMLElement>(FOCUSABLE)).filter((el) => el.tabIndex >= 0);
      const first = items[0];
      const last = items[items.length - 1];
      if (!first || !last) return;
      if (event.shiftKey && document.activeElement === first) {
        event.preventDefault();
        last.focus();
      } else if (!event.shiftKey && document.activeElement === last) {
        event.preventDefault();
        first.focus();
      }
    };
    document.addEventListener('keydown', onKey);
    return () => {
      document.removeEventListener('keydown', onKey);
      previous?.focus();
    };
  }, []);

  const counts = MODES.map((m) => nodes.filter((n) => modes[n.id] === m).length);
  const current = activePreset(nodes, modes);
  const groupLabels: Record<ToolKind, { title: string; hint: string }> = {
    read: { title: p.groupRead, hint: p.groupReadHint },
    write: { title: p.groupWrite, hint: p.groupWriteHint },
    destructive: { title: p.groupDestructive, hint: p.groupDestructiveHint },
  };
  const modeLabels: Record<Mode, string> = { allow: p.allow, ask: p.ask, deny: p.deny };

  function onRadioKey(event: React.KeyboardEvent<HTMLDivElement>, id: string, mode: Mode) {
    const step = event.key === 'ArrowRight' || event.key === 'ArrowDown' ? 1 : event.key === 'ArrowLeft' || event.key === 'ArrowUp' ? -1 : 0;
    if (step === 0) return;
    event.preventDefault();
    const next = MODES[(MODES.indexOf(mode) + step + MODES.length) % MODES.length] as Mode;
    setModes((m) => ({ ...m, [id]: next }));
    const group = event.currentTarget;
    queueMicrotask(() => group.querySelectorAll<HTMLElement>('[role="radio"]')[MODES.indexOf(next)]?.focus());
  }

  async function save() {
    setError(null);
    setSaving(true);
    try {
      const plugins = project.plugins.map((r) => (r.pluginId === plugin.pluginId ? { ...r, tools: diffFromDefaults(nodes, modes) } : r));
      onSaved(await updateProject(project.id, { plugins }));
      onClose();
    } catch (e) {
      setError(mapDomainErrorMessage(e, t, p.saveError));
    } finally {
      setSaving(false);
    }
  }

  const chip = (active: boolean) => cn(BUTTON, 'h-8 border px-3', active ? 'border-accent/70 bg-accent/20 text-accent' : UNSELECTED);
  const presetButton = (preset: Preset, label: string) => (
    <button type="button" aria-pressed={current === preset} onClick={() => setModes(presetModes(nodes, preset))} className={chip(current === preset)}>
      {label}
    </button>
  );

  return (
    <>
    <div
      className="fixed inset-0 z-50 flex items-center justify-center bg-black/70 p-4 backdrop-blur-sm"
      role="presentation"
      onClick={(event) => {
        if (event.target === event.currentTarget) requestClose();
      }}
    >
      <div
        ref={dialogRef}
        role="dialog"
        aria-modal="true"
        aria-labelledby={titleId}
        aria-describedby={descId}
        className={cn(GLASS_PANEL_CLASS, 'max-h-[92vh] w-full max-w-[960px] overflow-y-auto rounded-[28px] p-6 text-ink shadow-2xl')}
      >
        <div className="flex flex-wrap items-start justify-between gap-4">
          <div>
            <h2 id={titleId} className="text-lg font-semibold">{p.title}</h2>
            <p id={descId} className="mt-1 text-xs text-muted">
              {plugin.name} · {p.description.replace('{project}', project.name)}
            </p>
          </div>
          <div className="flex gap-2">
            {presetButton('readOnly', p.presetReadOnly)}
            {presetButton('readWrite', p.presetReadWrite)}
            <button type="button" aria-pressed={current === 'custom'} disabled className={cn(chip(current === 'custom'), 'disabled:opacity-100')}>
              {p.presetCustom}
            </button>
          </div>
        </div>

        {GROUPS.map((kind) => {
          const rows = nodes.filter((n) => toolKind(n) === kind);
          if (rows.length === 0) return null;
          return (
            <section key={kind} className="mt-5">
              <h3 className="text-[11px] font-semibold uppercase tracking-wider">
                <span className={GROUP_COLOR[kind]}>{groupLabels[kind].title}</span>{' '}
                <span className="font-normal normal-case text-muted">{groupLabels[kind].hint}</span>
              </h3>
              <ul className="mt-2 space-y-2">
                {rows.map((node) => {
                  const mode = modes[node.id] as Mode;
                  const def = defaultMode(kind);
                  const description = typeof node.description === 'string' ? node.description : node.title;
                  return (
                    <li key={node.id} className="quant-glass-inset flex flex-wrap items-center gap-3 px-3 py-2 text-xs">
                      <span className="w-48 font-mono text-ink">{node.id}</span>
                      <span className="min-w-0 flex-1 text-muted">{description}</span>
                      {kind === 'destructive' && mode !== def ? <span className="font-semibold text-muted">{p.defaultHint.replace('{mode}', modeLabels[def].toLowerCase())}</span> : null}
                      <div role="radiogroup" aria-label={node.id} className="flex gap-1.5" onKeyDown={(e) => onRadioKey(e, node.id, mode)}>
                        {MODES.map((m) => (
                          <button
                            key={m}
                            type="button"
                            role="radio"
                            aria-checked={mode === m}
                            tabIndex={mode === m ? 0 : -1}
                            onClick={() => setModes((all) => ({ ...all, [node.id]: m }))}
                            className={cn(BUTTON, 'h-8 min-w-16 justify-center border px-3', mode === m ? SELECTED[m] : UNSELECTED)}
                          >
                            {modeLabels[m]}
                          </button>
                        ))}
                      </div>
                    </li>
                  );
                })}
              </ul>
            </section>
          );
        })}

        <div className="mt-6 rounded-2xl border border-amber-300/70 px-4 py-3 text-xs">
          <p className="font-semibold text-amber-300">{p.noteTitle}</p>
          <p className="mt-1 text-muted">{p.noteBody}</p>
        </div>
        {error ? (
          <div role="alert" className="mt-3 rounded-2xl border border-rose-400/70 px-4 py-3 text-xs text-rose-300">{error}</div>
        ) : null}

        <div className="mt-5 flex flex-wrap items-center justify-between gap-3">
          <p className="text-xs text-muted">{p.counter.replace('{allow}', String(counts[0])).replace('{ask}', String(counts[1])).replace('{deny}', String(counts[2]))}</p>
          <div className="flex gap-2">
            <button type="button" onClick={requestClose} className={`${BUTTON} border border-white/20 bg-white/10 text-ink`}>{p.cancel}</button>
            <button type="button" disabled={saving || !dirty} onClick={() => void save()} className={`${BUTTON} bg-accent text-page`}>{saving ? p.saving : p.save}</button>
          </div>
        </div>
      </div>
    </div>
    {confirming ? (
      <ConfirmDialog
        title={t.studio.confirm.title}
        message={p.discardConfirm}
        confirmLabel={t.studio.confirm.discard}
        cancelLabel={t.studio.confirm.keepEditing}
        onConfirm={onClose}
        onCancel={() => setConfirming(false)}
      />
    ) : null}
    </>
  );
}
