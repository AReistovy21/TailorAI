import { useEffect, useId, useRef, useState } from 'react';
import { GLASS_PANEL_CLASS } from '@/components/ui/GlassPanel';
import { useLabQuery } from '@/features/machines/hooks/useLabQuery';
import { ApiError } from '@/lib/http';
import { mapDomainErrorMessage, useT } from '@/lib/i18n';
import { cn } from '@/lib/utils';
import { installPluginPreset, listPluginPresets } from '../api';
import { type Plugin, PRESET_GROUPS, type Preset } from '../schemas';
import { McpPluginForm } from './McpPluginForm';
import { RemoteMcpPanel } from './RemoteMcpPanel';

const FOCUSABLE = 'button:not([disabled]), input:not([disabled])';
const BUTTON =
  'inline-flex h-9 items-center rounded-control px-4 text-xs font-semibold hover:opacity-90 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent disabled:opacity-50';

export interface AddPluginDialogProps {
  onClose: () => void;
  onAdded: (plugin: Plugin) => void;
  onRemoteChanged: () => void;
}

export function AddPluginDialog({ onClose, onAdded, onRemoteChanged }: AddPluginDialogProps) {
  const t = useT();
  const a = t.studio.settings.addPlugin;
  const titleId = useId();
  const descId = useId();
  const dialogRef = useRef<HTMLDivElement | null>(null);
  const [tab, setTab] = useState<'presets' | 'custom' | 'remote'>('presets');
  const [installedIds, setInstalledIds] = useState<Set<string>>(new Set());
  const [installError, setInstallError] = useState<string | null>(null);
  const [busy, setBusy] = useState<string | null>(null);
  const presets = useLabQuery(listPluginPresets, t.errors.forbidden, a.loadError);
  const groupNames: Record<string, string> = { code_host: a.groupCodeHost, cloud: a.groupCloud, data: a.groupData, tools: a.groupTools };

  useEffect(() => {
    const previous = document.activeElement instanceof HTMLElement ? document.activeElement : null;
    dialogRef.current?.querySelector<HTMLElement>('[role="tab"]')?.focus();
    const onKey = (event: KeyboardEvent) => {
      if (event.key === 'Escape') {
        event.preventDefault();
        onClose();
        return;
      }
      if (event.key !== 'Tab' || !dialogRef.current) return;
      const items = Array.from(dialogRef.current.querySelectorAll<HTMLElement>(FOCUSABLE));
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
  }, [onClose]);

  async function install(preset: Preset) {
    setInstallError(null);
    setBusy(preset.presetId);
    try {
      const plugin = await installPluginPreset(preset.presetId);
      setInstalledIds((ids) => new Set(ids).add(preset.presetId));
      onAdded(plugin);
    } catch (error) {
      const known = error instanceof ApiError ? (a.errors as Record<string, string>)[error.code] : undefined;
      setInstallError(known ?? mapDomainErrorMessage(error, t, a.genericError));
    } finally {
      setBusy(null);
    }
  }

  const tabClass = (active: boolean) => cn(BUTTON, 'border border-white/20', active ? 'bg-accent/20 text-accent' : 'bg-white/10 text-ink');
  const items = presets.data ?? [];

  return (
    <div
      className="fixed inset-0 z-50 flex items-center justify-center bg-black/70 p-4 backdrop-blur-sm"
      role="presentation"
      onClick={(event) => {
        if (event.target === event.currentTarget) onClose();
      }}
    >
      <div
        ref={dialogRef}
        role="dialog"
        aria-modal="true"
        aria-labelledby={titleId}
        aria-describedby={descId}
        className={cn(GLASS_PANEL_CLASS, 'max-h-[90vh] w-full max-w-[960px] overflow-y-auto rounded-[28px] p-6 text-ink shadow-2xl')}
      >
        <div className="flex items-start justify-between gap-4">
          <div>
            <h2 id={titleId} className="text-lg font-semibold">{a.title}</h2>
            <p id={descId} className="mt-1 text-xs text-muted">{a.description}</p>
          </div>
          <div role="tablist" className="flex gap-2">
            <button type="button" role="tab" aria-selected={tab === 'presets'} onClick={() => setTab('presets')} className={tabClass(tab === 'presets')}>{a.tabPresets}</button>
            <button type="button" role="tab" aria-selected={tab === 'custom'} onClick={() => setTab('custom')} className={tabClass(tab === 'custom')}>{a.tabCustom}</button>
            <button type="button" role="tab" aria-selected={tab === 'remote'} onClick={() => setTab('remote')} className={tabClass(tab === 'remote')}>{a.tabRemote}</button>
          </div>
        </div>

        {tab === 'remote' ? (
          <RemoteMcpPanel onChanged={onRemoteChanged} />
        ) : tab === 'custom' ? (
          <McpPluginForm onAdded={onAdded} onCancel={onClose} />
        ) : (
          <div className="mt-4">
            {presets.status === 'loading' && !presets.data ? <p className="text-xs text-muted">{a.loading}</p> : null}
            {!presets.data && presets.status !== 'loading' ? (
              <p role="alert" className="text-xs text-danger">{presets.errorMessage ?? a.loadError}</p>
            ) : null}
            {PRESET_GROUPS.map((group) => {
              const inGroup = items.filter((p) => p.group === group);
              if (inGroup.length === 0) return null;
              return (
                <section key={group} className="mb-5">
                  <h3 className="text-[11px] font-semibold uppercase tracking-wider text-accent">{groupNames[group]}</h3>
                  <ul className="mt-2 grid gap-3 sm:grid-cols-2">
                    {inGroup.map((p) => {
                      const done = p.installed || installedIds.has(p.presetId);
                      return (
                        <li key={p.presetId} className="quant-glass-inset flex flex-col gap-2 p-3 text-xs">
                          <div className="flex items-center gap-3">
                            <span aria-hidden="true" className="flex h-8 w-8 items-center justify-center rounded-lg bg-accent/20 font-semibold text-accent">
                              {p.name.slice(0, 1).toUpperCase()}
                            </span>
                            <div className="min-w-0 flex-1">
                              <p className="font-semibold text-ink">{p.name}</p>
                              <p className="text-muted">{p.description}</p>
                            </div>
                            <button
                              type="button"
                              disabled={done || busy !== null}
                              aria-label={(done ? a.installed : a.install).replace('{name}', p.name)}
                              onClick={() => void install(p)}
                              className={`${BUTTON} ${done ? 'border border-white/20 bg-white/10 text-ink' : 'bg-accent text-page'}`}
                            >
                              {done ? a.installedShort : a.installShort}
                            </button>
                          </div>
                          {p.networkHosts.length > 0 ? (
                            <p className="text-muted">
                              {a.hostsLabel}: {p.networkHosts.map((h) => <code key={h} className="mr-1 font-mono text-ink">{h}</code>)}
                            </p>
                          ) : null}
                          {p.tools.length > 0 ? (
                            <div>
                              <p className="text-[11px] font-semibold uppercase tracking-wider text-muted">{a.toolsLabel}</p>
                              <ul className="mt-1 flex flex-wrap gap-1.5">
                                {p.tools.map((tool) => (
                                  <li key={tool.id} className="rounded-full border border-white/15 px-2 py-0.5">
                                    <span>{tool.title}</span>{' '}
                                    {tool.destructive ? <span className="text-rose-300">{a.toolDestructive}</span> : tool.writes ? <span className="text-amber-300">{a.toolWrites}</span> : null}
                                  </li>
                                ))}
                              </ul>
                            </div>
                          ) : null}
                        </li>
                      );
                    })}
                  </ul>
                </section>
              );
            })}
            {installError ? (
              <div role="alert" className="rounded-2xl border border-rose-400/70 px-4 py-3 text-xs text-rose-300">{installError}</div>
            ) : null}
            <div className="mt-2 flex justify-end">
              <button type="button" onClick={onClose} className={`${BUTTON} border border-white/20 bg-white/10 text-ink`}>{a.close}</button>
            </div>
          </div>
        )}
      </div>
    </div>
  );
}
