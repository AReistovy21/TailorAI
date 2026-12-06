import { useCallback, useEffect, useRef, useState } from 'react';
import { GlassPanel } from '@/components/ui/GlassPanel';
import { SectionTabs, type SectionTabItem } from '@/components/ui/SectionTabs';
import { useT } from '@/lib/i18n';
import { getRunChanges, getWorkFile, listWorkFiles } from '../api';
import type { RunView } from '../runEvents';
import type { FileContent, FileList, RunChanges } from '../schemas';
import { terminalEntries } from '../terminal';

type LiveTab = 'terminal' | 'files' | 'diff';
const POLL_MS = 3000;
const MONO = 'max-h-80 overflow-auto whitespace-pre-wrap break-words font-mono text-[11px] text-ink';

// Loads once, then every 3 s while the run is active; a failed poll keeps the last data.
function usePolled<T>(fetcher: () => Promise<T>, live: boolean): { data: T | null; failed: boolean } {
  const [data, setData] = useState<T | null>(null);
  const [failed, setFailed] = useState(false);
  useEffect(() => {
    let stopped = false;
    const load = () =>
      fetcher()
        .then((value) => {
          if (stopped) return;
          setData(value);
          setFailed(false);
        })
        .catch(() => {
          if (!stopped) setFailed(true);
        });
    void load();
    if (!live) return () => (stopped = true);
    const timer = setInterval(() => void load(), POLL_MS);
    return () => {
      stopped = true;
      clearInterval(timer);
    };
  }, [fetcher, live]);
  return { data, failed };
}

function Terminal({ view }: { view: RunView }) {
  const t = useT();
  const entries = terminalEntries(view.events);
  const box = useRef<HTMLDivElement>(null);
  const pinned = useRef(true);
  useEffect(() => {
    const el = box.current;
    if (el && pinned.current) el.scrollTop = el.scrollHeight;
  }, [entries.length, view.lastSeq]);
  const onScroll = () => {
    const el = box.current;
    if (el) pinned.current = el.scrollHeight - el.scrollTop - el.clientHeight < 24;
  };
  return (
    <div ref={box} onScroll={onScroll} role="log" aria-live="off" aria-label={t.studio.live.tabTerminal} tabIndex={0} className={`${MONO} quant-glass-inset p-3 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent`}>
      {entries.length === 0 ? <p className="text-faint">{t.studio.live.terminalEmpty}</p> : null}
      {entries.map((e) => (
        <div key={e.callId} className="mb-2">
          <p className="text-accent">$ {e.command}</p>
          {e.output ? <p className="text-muted">{e.output}</p> : null}
          <p className={e.status === 'failed' ? 'text-danger' : 'text-faint'}>{t.studio.live.status[e.status]}</p>
        </div>
      ))}
    </div>
  );
}

function Files({ projectId, live }: { projectId: string; live: boolean }) {
  const t = useT();
  const fetcher = useCallback(() => listWorkFiles(projectId), [projectId]);
  const { data, failed } = usePolled<FileList>(fetcher, live);
  const [open, setOpen] = useState<FileContent | null>(null);
  const [readError, setReadError] = useState(false);
  const read = (path: string) => {
    setReadError(false);
    getWorkFile(projectId, path).then(setOpen, () => {
      setOpen(null);
      setReadError(true);
    });
  };
  const files = data?.items.filter((i) => !i.isDir) ?? [];
  return (
    <div className="grid gap-3 md:grid-cols-[minmax(0,260px)_minmax(0,1fr)]">
      <div>
        {failed ? <p role="alert" className="text-xs text-danger">{t.studio.live.loadError}</p> : null}
        {data && files.length === 0 ? <p className="text-xs text-muted">{t.studio.files.empty}</p> : null}
        <ul className="space-y-1">
          {files.map((f) => (
            <li key={f.path}>
              <button type="button" onClick={() => read(f.path)} className="w-full truncate rounded-control px-2 py-1 text-left font-mono text-xs text-ink hover:bg-white/10 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent">
                {f.path}
              </button>
            </li>
          ))}
        </ul>
      </div>
      <div>
        {readError ? <p role="alert" className="text-xs text-danger">{t.studio.live.notText}</p> : null}
        {open ? (
          <>
            <p className="mb-1 font-mono text-xs text-muted">{open.path}</p>
            <pre className={`${MONO} quant-glass-inset p-3`}>{open.content}</pre>
            {open.truncated ? <p className="mt-1 text-xs text-amber-300">{t.studio.live.cut}</p> : null}
          </>
        ) : (
          <p className="text-xs text-faint">{t.studio.live.pick}</p>
        )}
      </div>
    </div>
  );
}

const LINE_TONE = (line: string) => (line.startsWith('+') && !line.startsWith('+++') ? 'text-emerald-300' : line.startsWith('-') && !line.startsWith('---') ? 'text-danger' : 'text-ink');

function Diff({ projectId, runId, live }: { projectId: string; runId: string; live: boolean }) {
  const t = useT();
  const fetcher = useCallback(() => getRunChanges(projectId, runId), [projectId, runId]);
  const { data, failed } = usePolled<RunChanges>(fetcher, live);
  return (
    <div className="space-y-3">
      {failed ? <p role="alert" className="text-xs text-danger">{t.studio.live.loadError}</p> : null}
      {data && data.items.length === 0 ? <p className="text-xs text-muted">{t.studio.live.noChanges}</p> : null}
      {data?.items.map((c) => (
        <section key={c.path} aria-label={c.path}>
          <p className="mb-1 font-mono text-xs text-muted">
            {c.path} <span className="text-faint">({t.studio.live.changeStatus[c.status]})</span>
          </p>
          <pre className={`${MONO} quant-glass-inset p-3`}>
            {c.diff.split('\n').map((line, i) => (
              <span key={i} className={`block ${LINE_TONE(line)}`}>
                {line}
              </span>
            ))}
          </pre>
        </section>
      ))}
    </div>
  );
}

export interface LivePanelProps {
  projectId: string;
  runId: string | null;
  view: RunView;
  live: boolean;
}

export function LivePanel({ projectId, runId, view, live }: LivePanelProps) {
  const t = useT();
  const [tab, setTab] = useState<LiveTab>('terminal');
  const tabs: readonly SectionTabItem<LiveTab>[] = [
    { id: 'terminal', label: t.studio.live.tabTerminal },
    { id: 'files', label: t.studio.live.tabFiles },
    { id: 'diff', label: t.studio.live.tabDiff },
  ];
  return (
    <GlassPanel className="rounded-[28px]">
      <SectionTabs idPrefix="live" ariaLabel={t.studio.live.tabsLabel} tabs={tabs} activeTab={tab} onSelectTab={setTab}>
        <div className="pt-3">
          {tab === 'terminal' ? <Terminal view={view} /> : null}
          {tab === 'files' ? <Files projectId={projectId} live={live} /> : null}
          {tab === 'diff' ? runId ? <Diff projectId={projectId} runId={runId} live={live} /> : <p className="text-xs text-muted">{t.studio.live.noRun}</p> : null}
        </div>
      </SectionTabs>
    </GlassPanel>
  );
}
