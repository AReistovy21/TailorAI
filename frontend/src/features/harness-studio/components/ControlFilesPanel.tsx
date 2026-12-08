import { useCallback, useEffect, useRef, useState } from 'react';
import { GlassPanel } from '@/components/ui/GlassPanel';
import { useLabQuery } from '@/features/machines/hooks/useLabQuery';
import { ApiError } from '@/lib/http';
import { mapDomainErrorMessage, useT } from '@/lib/i18n';
import { cn } from '@/lib/utils';
import { deleteControlFile, getControl, getControlFile, putControlFile } from '../api';
import { MAX_CONTROL_BYTES } from '../schemas';
import { ConfirmDialog } from './ConfirmDialog';

const BUTTON =
  'inline-flex h-9 items-center rounded-control px-4 text-xs font-semibold hover:opacity-90 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent disabled:opacity-50';
const SECONDARY = `${BUTTON} border border-white/20 bg-white/10 text-ink`;
const FIELD =
  'quant-glass-inset w-full px-3.5 py-2.5 text-xs text-ink focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent';

interface Banner {
  tone: 'danger' | 'warning';
  title: string;
  text: string;
  retry?: boolean;
}

const bytesOf = (text: string) => new TextEncoder().encode(text).length;
const kb = (bytes: number) => (bytes / 1024).toFixed(1);

function BannerView({ banner, onRetry, retryLabel }: { banner: Banner; onRetry: () => void; retryLabel: string }) {
  return (
    <div
      role="alert"
      className={cn(
        'flex items-start justify-between gap-3 rounded-2xl border px-4 py-3 text-xs',
        banner.tone === 'danger' ? 'border-rose-400/70 text-rose-300' : 'border-amber-300/70 text-amber-300',
      )}
    >
      <div>
        <p className="font-semibold">{banner.title}</p>
        <p className="mt-1 text-muted">{banner.text}</p>
      </div>
      {banner.retry ? (
        <button type="button" onClick={onRetry} className={SECONDARY}>
          {retryLabel}
        </button>
      ) : null}
    </div>
  );
}

export interface ControlFilesPanelProps {
  projectId: string;
  requestedFile?: { path: string; seq: number } | null;
}

export function ControlFilesPanel({ projectId, requestedFile }: ControlFilesPanelProps) {
  const t = useT();
  const c = t.studio.control;
  const fetcher = useCallback(() => getControl(projectId), [projectId]);
  const scan = useLabQuery(fetcher, t.errors.forbidden, c.loadError);
  const [path, setPath] = useState<string | null>(null);
  const [original, setOriginal] = useState('');
  const [text, setText] = useState('');
  const [opening, setOpening] = useState(false);
  const [saving, setSaving] = useState(false);
  const [banner, setBanner] = useState<Banner | null>(null);
  const [creating, setCreating] = useState(false);
  const [newPath, setNewPath] = useState('');
  const [confirmingDelete, setConfirmingDelete] = useState(false);
  const [pendingOpen, setPendingOpen] = useState<string | null>(null);
  const retryRef = useRef<() => void>(() => undefined);
  const latestRef = useRef<string | null>(null);
  const dirty = path !== null && text !== original;

  const open = useCallback(
    async (target: string, discard = false) => {
      if (dirty && target !== path && !discard) {
        setPendingOpen(target);
        return;
      }
      latestRef.current = target;
      setPath(target);
      setBanner(null);
      setConfirmingDelete(false);
      setOpening(true);
      try {
        const file = await getControlFile(projectId, target);
        if (latestRef.current !== target) return;
        setOriginal(file.content);
        setText(file.content);
      } catch {
        setPath(null);
        setBanner({ tone: 'danger', title: c.openError, text: '' });
      } finally {
        setOpening(false);
      }
    },
    [projectId, c.openError, dirty, path],
  );

  // Warn before the tab is closed with an unsaved text.
  useEffect(() => {
    if (!dirty) return;
    const warn = (event: BeforeUnloadEvent) => event.preventDefault();
    window.addEventListener('beforeunload', warn);
    return () => window.removeEventListener('beforeunload', warn);
  }, [dirty]);

  // Shared by save and create: checks size and extension before sending; Retry repeats the same call.
  async function write(target: string, content: string, onDone: () => void | Promise<void>): Promise<void> {
    if (!target.toLowerCase().endsWith('.md')) {
      setBanner({ tone: 'warning', title: c.notMdTitle, text: c.notMd });
      return;
    }
    if (bytesOf(content) > MAX_CONTROL_BYTES) {
      setBanner({ tone: 'warning', title: c.tooLargeTitle, text: c.tooLarge.replace('{name}', target).replace('{kb}', kb(bytesOf(content))) });
      return;
    }
    setSaving(true);
    setBanner(null);
    try {
      await putControlFile(projectId, target, content);
      await scan.refresh();
      await onDone();
    } catch (error) {
      setBanner(
        error instanceof ApiError
          ? { tone: 'danger', title: c.saveErrorTitle, text: mapDomainErrorMessage(error, t, c.saveError.replace('{name}', target)) }
          : { tone: 'danger', title: c.networkTitle, text: c.network, retry: true },
      );
      retryRef.current = () => void write(target, content, onDone);
    } finally {
      setSaving(false);
    }
  }

  async function save() {
    if (path === null) return;
    const sent = text;
    await write(path, sent, () => setOriginal(sent));
  }

  async function create(target: string) {
    const name = target.trim();
    if (files.some((f) => f.path === name)) {
      setBanner({ tone: 'warning', title: c.existsTitle, text: c.exists.replace('{name}', name) });
      return;
    }
    await write(name, `# ${name.replace(/\.md$/i, '')}\n`, async () => {
      setCreating(false);
      setNewPath('');
      await open(name);
    });
  }

  async function remove() {
    if (path === null) return;
    setSaving(true);
    try {
      await deleteControlFile(projectId, path);
      setPath(null);
      setConfirmingDelete(false);
      await scan.refresh();
    } catch (error) {
      setBanner({ tone: 'danger', title: c.saveErrorTitle, text: mapDomainErrorMessage(error, t, c.saveError.replace('{name}', path)) });
    } finally {
      setSaving(false);
    }
  }

  const files = scan.data?.files ?? [];
  const current = files.find((f) => f.path === path);
  const showEmpty = scan.status === 'ready' && files.length === 0 && !creating && path === null;
  const handledSeqRef = useRef(0);

  useEffect(() => {
    if (!requestedFile || scan.status !== 'ready') return;
    if (handledSeqRef.current === requestedFile.seq) return;
    handledSeqRef.current = requestedFile.seq;
    if (files.some((f) => f.path === requestedFile.path)) {
      void open(requestedFile.path);
    } else {
      void write(requestedFile.path, `# ${requestedFile.path.replace(/\.md$/i, '')}\n`, async () => {
        setCreating(false);
        setNewPath('');
        await open(requestedFile.path);
      });
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [requestedFile, scan.status]);

  return (
    <>
    {pendingOpen !== null ? (
      <ConfirmDialog
        title={t.studio.confirm.title}
        message={c.discardConfirm}
        confirmLabel={t.studio.confirm.discard}
        cancelLabel={t.studio.confirm.keepEditing}
        onConfirm={() => {
          const target = pendingOpen;
          setPendingOpen(null);
          void open(target, true);
        }}
        onCancel={() => setPendingOpen(null)}
      />
    ) : null}
    <div className="grid gap-4 lg:grid-cols-[260px_minmax(0,1fr)_240px]">
      <GlassPanel className="rounded-[28px]">
        <h2 className="text-[10px] font-semibold uppercase tracking-wider text-accent">{c.listHeading}</h2>
        {scan.status === 'loading' ? <p className="mt-3 text-xs text-muted">{c.loading}</p> : null}
        {scan.errorMessage ? (
          <p role="alert" className="mt-3 text-xs text-danger">
            {scan.errorMessage}
          </p>
        ) : null}
        <ul className="mt-3 space-y-1">
          {files.map((f) => (
            <li key={f.path}>
              <button
                type="button"
                onClick={() => void open(f.path)}
                aria-current={f.path === path ? 'true' : undefined}
                className={cn(
                  'flex w-full items-center justify-between rounded-control border px-3 py-2 text-left font-mono text-xs text-ink focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent',
                  f.path === path ? 'border-accent' : 'border-transparent hover:bg-white/10',
                )}
              >
                <span className="truncate">{f.path}</span>
                {f.path === path && dirty ? <span className="text-amber-300">*</span> : null}
              </button>
            </li>
          ))}
        </ul>
        <p className="mt-4 text-[11px] text-faint">{c.limitNote}</p>
        {creating ? (
          <form
            className="mt-4 space-y-2"
            onSubmit={(e) => {
              e.preventDefault();
              void create(newPath);
            }}
          >
            <label htmlFor="studio-new-control" className="text-xs text-muted">
              {c.newFileLabel}
            </label>
            <input id="studio-new-control" value={newPath} onChange={(e) => setNewPath(e.target.value)} autoComplete="off" className={FIELD} />
            <p className="text-[11px] text-faint">{c.newFileHelp}</p>
            <div className="flex gap-2">
              <button type="submit" disabled={saving} className={`${BUTTON} bg-accent text-page`}>
                {c.create}
              </button>
              <button type="button" onClick={() => setCreating(false)} className={SECONDARY}>
                {c.cancel}
              </button>
            </div>
          </form>
        ) : (
          <button type="button" onClick={() => setCreating(true)} className={`${SECONDARY} mt-4 w-full justify-center`}>
            {c.newFile}
          </button>
        )}
        <div className="mt-4 space-y-1 border-t border-white/10 pt-3 text-[11px] leading-relaxed text-muted">
          {c.helpLines.map((line, i) => (
            <p key={i}>{line}</p>
          ))}
        </div>
      </GlassPanel>

      <GlassPanel className="rounded-[28px]">
        {showEmpty ? (
          <div className="mx-auto max-w-sm py-10 text-center">
            <h2 className="text-lg font-semibold text-ink">{c.emptyTitle}</h2>
            <p className="mt-2 text-xs text-muted">{c.emptyBody}</p>
            <button type="button" disabled={saving} onClick={() => void create('AGENTS.md')} className={`${BUTTON} mt-5 bg-accent text-page`}>
              {c.createAgents}
            </button>
          </div>
        ) : path === null ? (
          <p className="text-xs text-muted">{c.selectFile}</p>
        ) : (
          <div className="space-y-3">
            <div>
              <h2 className="text-lg font-semibold text-ink">{path}</h2>
              <p className="mt-1 text-xs text-muted" aria-live="polite">
                {dirty ? <span className="text-amber-300">{c.unsaved}</span> : c.saved}
              </p>
            </div>
            {opening ? <p className="text-xs text-muted">{c.opening}</p> : null}
            <label htmlFor="studio-control-editor" className="sr-only">
              {c.editorLabel}
            </label>
            <textarea
              id="studio-control-editor"
              aria-label={c.editorLabel}
              value={text}
              onChange={(e) => setText(e.target.value)}
              disabled={opening}
              spellCheck={false}
              rows={18}
              className={`${FIELD} font-mono leading-relaxed`}
            />
            <p className="text-[11px] text-faint">{c.hint}</p>
            {banner ? <BannerView banner={banner} onRetry={() => retryRef.current()} retryLabel={c.retry} /> : null}
            <div className="flex flex-wrap items-center gap-2">
              <button type="button" disabled={saving || opening || !dirty} onClick={() => void save()} className={`${BUTTON} bg-accent text-page`}>
                {saving ? c.saving : c.save}
              </button>
              <button type="button" disabled={!dirty} onClick={() => setText(original)} className={SECONDARY}>
                {c.revert}
              </button>
            </div>
          </div>
        )}
        {path === null && banner ? (
          <div className="mt-3">
            <BannerView banner={banner} onRetry={() => retryRef.current()} retryLabel={c.retry} />
          </div>
        ) : null}
      </GlassPanel>

      <GlassPanel className="rounded-[28px]">
        {current ? (
          <div className="flex h-full flex-col gap-4 text-xs">
            <div>
              <p className="text-muted">{c.sizeLabel}</p>
              <p className="text-ink">{c.sizeOf.replace('{kb}', kb(current.size))}</p>
            </div>
            <div>
              <p className="text-muted">{c.hashLabel}</p>
              <p className="font-mono text-ink" title={current.sha256}>
                {current.sha256.slice(0, 6)}…{current.sha256.slice(-6)}
              </p>
            </div>
            {!current.valid ? <p className="text-amber-300">{c.invalidFile}</p> : null}
            <div className="mt-auto">
              {confirmingDelete ? (
                <div role="alertdialog" aria-label={c.delete} className="space-y-2">
                  <p className="text-ink">{c.deleteConfirmText.replace('{name}', current.path)}</p>
                  <div className="flex gap-2">
                    <button type="button" disabled={saving} onClick={() => void remove()} className={`${BUTTON} bg-red-700/85 text-white`}>
                      {c.deleteConfirm}
                    </button>
                    <button type="button" onClick={() => setConfirmingDelete(false)} className={SECONDARY}>
                      {c.cancel}
                    </button>
                  </div>
                </div>
              ) : (
                <button type="button" onClick={() => setConfirmingDelete(true)} className="text-xs font-semibold text-rose-400 hover:underline focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent">
                  {c.delete}
                </button>
              )}
            </div>
          </div>
        ) : null}
      </GlassPanel>
    </div>
    </>
  );
}
