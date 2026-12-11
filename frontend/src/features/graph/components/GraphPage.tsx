// Derived from LearnHarness components/graph-view.tsx (AGPL-3.0, Amos Blomqvist,
// github.com/amosblomqvist/learnharness); see NOTICE.md. Wired to the TailorAI graph API.
import { useCallback, useEffect, useMemo, useState } from 'react';
import { ListTree, Loader2, Trash2, Waypoints } from 'lucide-react';
import { Link, useNavigate, useSearchParams } from 'react-router-dom';
import { cancelJob } from '@/features/jobs/api';
import { useJobStream } from '@/features/jobs/hooks/useJobStream';
import { FileTree } from '@/components/ui/FileTree';
import { listSourceFiles, ocrPdfs } from '@/features/files/api';
import { TagBar } from '@/features/files/components/TagBar';
import { ApiError } from '@/lib/http';
import { mapDomainErrorMessage, useT } from '@/lib/i18n';
import { useLabQuery } from '@/lib/useLabQuery';
import { generateDemoGraph } from '../demo';
import { buildGraph, deleteGraph, getGraph, getGraphNode, type NodeDetail } from '../api';
import { ChainTable } from './ChainTable';
import { DeleteGraphDialog } from './DeleteGraphDialog';
import { GraphCanvas } from './GraphCanvas';
import { NodeCard } from './NodeCard';

const CHROME = 'rounded-xl border bg-card/85 shadow-lg backdrop-blur';

export function GraphPage() {
  const t = useT();
  const navigate = useNavigate();

  const graphQuery = useLabQuery(useCallback(() => getGraph(), []), t.errors.forbidden, t.graph.loadError);
  const notesQuery = useLabQuery(
    useCallback(() => listSourceFiles(), []),
    t.errors.forbidden,
    t.exams.notesLoadError,
  );

  const [showNotePicker, setShowNotePicker] = useState(false);
  const [selectedNoteIds, setSelectedNoteIds] = useState<string[]>([]);
  const [isStartingBuild, setIsStartingBuild] = useState(false);
  const [buildError, setBuildError] = useState<string | null>(null);
  const [aiNotConfigured, setAiNotConfigured] = useState(false);
  const [activeJobId, setActiveJobId] = useState<string | null>(null);
  const [jobKind, setJobKind] = useState<'build' | 'ocr'>('build');
  const [noText, setNoText] = useState(false);
  const stream = useJobStream(activeJobId);
  const [isCancelling, setIsCancelling] = useState(false);

  const [selectedNodeId, setSelectedNodeId] = useState<string | null>(null);
  const [nodeDetail, setNodeDetail] = useState<NodeDetail | null>(null);
  const [nodeState, setNodeState] = useState<'loading' | 'ready' | 'error'>('loading');
  const [nodeError, setNodeError] = useState<string | null>(null);

  const [chainsOpen, setChainsOpen] = useState(false);
  const [confirmDeleteOpen, setConfirmDeleteOpen] = useState(false);
  const [isDeleting, setIsDeleting] = useState(false);
  const [deleteError, setDeleteError] = useState<string | null>(null);

  const refreshGraph = graphQuery.refresh;
  useEffect(() => {
    if (!stream.isComplete || !activeJobId) return;
    if (jobKind === 'ocr') void handleBuild();
    else void refreshGraph();
    // eslint-disable-next-line react-hooks/exhaustive-deps -- runs once per finished job
  }, [stream.isComplete, activeJobId]);

  // ?demo=1 shows generated data (about 150 nodes) to judge the look; nothing is saved
  const [params] = useSearchParams();
  const demo = useMemo(() => (params.get('demo') === '1' ? generateDemoGraph() : null), [params]);
  const [activeTag, setActiveTag] = useState<string | null>(null);
  const allNodes = useMemo(() => demo?.nodes ?? graphQuery.data?.nodes ?? [], [demo, graphQuery.data]);
  const allChains = useMemo(() => demo?.chains ?? graphQuery.data?.chains ?? [], [demo, graphQuery.data]);
  const tagList = useMemo(() => [...new Set(allNodes.flatMap((n) => n.tags))].sort(), [allNodes]);
  // client side filter: nodes with the tag, and chains whose premises and conclusion all survive
  const nodes = useMemo(() => (activeTag ? allNodes.filter((n) => n.tags.includes(activeTag)) : allNodes), [allNodes, activeTag]);
  const chains = useMemo(() => {
    if (!activeTag) return allChains;
    const ids = new Set(nodes.map((n) => n.id));
    return allChains.filter((c) => ids.has(c.conclusionId) && c.premiseIds.every((p) => ids.has(p)));
  }, [allChains, nodes, activeTag]);
  const labels = useMemo(() => new Map(nodes.map((n) => [n.id, n.text])), [nodes]);
  const notes = useMemo(() => notesQuery.data ?? [], [notesQuery.data]);
  // The PDFs the graph would read (the picked ones, folders expanded; all when none is picked), at most 10.
  const ocrTargets = useMemo(() => {
    const folders = notes.filter((n) => n.isFolder && selectedNoteIds.includes(n.id)).map((n) => `${n.title}/`);
    return notes
      .filter((n) => !n.isFolder && n.title.toLowerCase().endsWith('.pdf'))
      .filter((n) => selectedNoteIds.length === 0 || selectedNoteIds.includes(n.id) || folders.some((f) => n.title.startsWith(f)))
      .slice(0, 10)
      .map((n) => n.id);
  }, [notes, selectedNoteIds]);

  const unauthorized = (error: unknown) => {
    if (error instanceof ApiError && error.status === 401) {
      navigate('/login', { replace: true });
      return true;
    }
    return false;
  };

  const handleBuild = async () => {
    setBuildError(null);
    setAiNotConfigured(false);
    setNoText(false);
    setIsStartingBuild(true);
    try {
      const job = await buildGraph(selectedNoteIds.length > 0 ? selectedNoteIds : null);
      setJobKind('build');
      setActiveJobId(job.id);
    } catch (error) {
      if (unauthorized(error)) return;
      if (error instanceof ApiError && error.code === 'no_notes' && ocrTargets.length > 0) setNoText(true);
      else if (error instanceof ApiError && error.code === 'ai_not_configured') setAiNotConfigured(true);
      else setBuildError(mapDomainErrorMessage(error, t, t.graph.buildError));
    } finally {
      setIsStartingBuild(false);
    }
  };

  const handleOcr = async () => {
    setBuildError(null);
    setNoText(false);
    setIsStartingBuild(true);
    try {
      const job = await ocrPdfs(ocrTargets);
      setJobKind('ocr');
      setActiveJobId(job.id);
    } catch (error) {
      if (unauthorized(error)) return;
      setBuildError(mapDomainErrorMessage(error, t, t.graph.ocrError));
    } finally {
      setIsStartingBuild(false);
    }
  };

  const handleStop = async () => {
    if (!activeJobId) return;
    setIsCancelling(true);
    try {
      await cancelJob(activeJobId);
    } catch (error) {
      if (!unauthorized(error)) setBuildError(mapDomainErrorMessage(error, t, t.graph.buildError));
    } finally {
      setIsCancelling(false);
    }
  };

  const selectNode = async (id: string | null) => {
    setSelectedNodeId(id);
    if (id === null) return;
    const demoNode = demo?.nodes.find((n) => n.id === id);
    if (demoNode) {
      setNodeDetail({
        ...demoNode,
        sources: [{ noteId: demoNode.noteIds[0], noteTitle: demoNode.noteIds[0], quote: demoNode.quote }],
        chainIds: chains.filter((c) => c.conclusionId === id || c.premiseIds.includes(id)).map((c) => c.id),
      });
      setNodeState('ready');
      return;
    }
    setNodeState('loading');
    setNodeError(null);
    try {
      const detail = await getGraphNode(id);
      setNodeDetail(detail);
      setNodeState('ready');
    } catch (error) {
      if (unauthorized(error)) return;
      setNodeError(mapDomainErrorMessage(error, t, t.graph.panel.loadError));
      setNodeState('error');
    }
  };

  const handleDelete = async () => {
    setDeleteError(null);
    setIsDeleting(true);
    try {
      await deleteGraph(activeTag ?? undefined);
      setConfirmDeleteOpen(false);
      setActiveTag(null);
      setSelectedNodeId(null);
      setNodeDetail(null);
      await refreshGraph();
    } catch (error) {
      if (unauthorized(error)) return;
      setDeleteError(mapDomainErrorMessage(error, t, t.graph.deleteError));
    } finally {
      setIsDeleting(false);
    }
  };

  const isJobRunning =
    activeJobId !== null && !stream.isComplete && !stream.isError && stream.status !== 'cancelled';
  const busy = isStartingBuild || isJobRunning;
  const isEmpty = allNodes.length === 0;
  const jobCancelled = stream.status === 'cancelled';
  const jobError = stream.isError && !jobCancelled ? (stream.error?.message ?? t.graph.buildError) : null;

  const buildControls = (
    <div className="flex flex-col items-end gap-2">
      <div className={`${CHROME} flex items-center gap-1 px-1 py-[3px]`}>
        <button
          type="button"
          aria-expanded={showNotePicker}
          onClick={() => setShowNotePicker((v) => !v)}
          className="flex h-7 items-center rounded-lg px-2.5 text-xs text-muted-foreground transition-colors hover:bg-accent"
        >
          {selectedNoteIds.length > 0
            ? `${selectedNoteIds.length} ${t.graph.selectedNotesCount}`
            : t.graph.selectNotesToggle}
        </button>
        {!isEmpty ? (
          <button
            type="button"
            data-testid="open-chain-table"
            onClick={() => setChainsOpen(true)}
            className="flex h-7 items-center gap-1.5 rounded-lg px-2.5 text-xs text-muted-foreground transition-colors hover:bg-accent"
          >
            <ListTree className="size-3" aria-hidden="true" />
            {t.graph.chainsOpen}
          </button>
        ) : null}
        {!isEmpty ? (
          <button
            type="button"
            onClick={() => setConfirmDeleteOpen(true)}
            className="flex h-7 items-center gap-1.5 rounded-lg px-2.5 text-xs text-muted-foreground transition-colors hover:bg-accent hover:text-destructive"
          >
            <Trash2 className="size-3" aria-hidden="true" />
            {activeTag ? t.graph.deleteTagButton.replace('{tag}', activeTag) : t.graph.deleteButton}
          </button>
        ) : null}
        <button
          type="button"
          disabled={busy}
          onClick={() => void handleBuild()}
          className="flex h-7 items-center gap-1.5 rounded-lg bg-primary px-3 text-xs font-medium text-primary-foreground transition-opacity hover:opacity-90 disabled:opacity-50"
        >
          {busy ? <Loader2 className="size-3 animate-spin motion-reduce:animate-none" aria-hidden="true" /> : null}
          {busy ? (isJobRunning && jobKind === 'ocr' ? t.graph.ocrRunning : t.graph.buildingButton) : t.graph.buildButton}
        </button>
      </div>

      {showNotePicker ? (
        <div className={`${CHROME} max-h-72 w-80 overflow-y-auto p-2`}>
          <p className="px-1 pb-1 text-[11px] text-muted-foreground">{t.graph.allNotesHint}</p>
          <FileTree items={notes} emptyText={t.exams.notesEmpty} selected={selectedNoteIds} onChange={setSelectedNoteIds} />
        </div>
      ) : null}

      {isJobRunning ? (
        <div
          role="status"
          data-testid="graph-extraction-pill"
          className="flex items-center gap-2 rounded-full border bg-card/85 px-3 py-1.5 text-xs text-muted-foreground shadow-lg backdrop-blur"
        >
          <Loader2 className="size-3.5 shrink-0 animate-spin motion-reduce:animate-none" aria-hidden="true" />
          <span>{t.graph.buildingPill}</span>
          <span className="max-w-48 truncate text-foreground">{stream.message ?? ''}</span>
          <span className="tabular-nums">{Math.round(stream.progress)}%</span>
          <button
            type="button"
            onClick={() => void handleStop()}
            disabled={isCancelling}
            className="rounded-full border px-2 py-0.5 text-foreground hover:bg-accent focus-visible:outline focus-visible:outline-1 focus-visible:outline-ring disabled:opacity-50"
          >
            {isCancelling ? t.common.cancelling : t.graph.stopBuild}
          </button>
        </div>
      ) : null}
      {isJobRunning && stream.logs.length > 0 ? (
        <ul
          aria-label={t.graph.logsHeading}
          className={`${CHROME} max-h-32 w-72 space-y-0.5 overflow-y-auto p-2 font-mono text-[11px] text-muted-foreground`}
        >
          {stream.logs.slice(-20).map((entry) => (
            <li key={entry.seq} className="break-words">{entry.line}</li>
          ))}
        </ul>
      ) : null}

      {aiNotConfigured ? (
        <div role="alert" className={`${CHROME} flex w-72 flex-col gap-1 p-3 text-xs text-foreground`}>
          <span>{t.graph.aiNotConfiguredPrefix}</span>
          <Link to="/settings" className="font-medium underline underline-offset-2">
            {t.graph.aiNotConfiguredLink}
          </Link>
        </div>
      ) : null}
      {noText ? (
        <div role="alert" className={`${CHROME} flex w-72 flex-col items-start gap-2 p-3 text-xs text-foreground`}>
          <span>{t.errors.codes.no_notes}</span>
          <button
            type="button"
            onClick={() => void handleOcr()}
            className="rounded-lg bg-primary px-3 py-1.5 font-medium text-primary-foreground hover:opacity-90"
          >
            {t.graph.ocrButton}
          </button>
        </div>
      ) : null}
      {jobCancelled && !buildError ? (
        <p role="status" className={`${CHROME} w-72 p-3 text-xs text-muted-foreground`}>{t.graph.buildCancelled}</p>
      ) : null}
      {buildError || jobError ? (
        <p role="alert" className={`${CHROME} w-72 p-3 text-xs text-destructive`}>{buildError ?? jobError}</p>
      ) : null}
    </div>
  );

  return (
    <section
      aria-label={t.graph.heading}
      className="relative h-[calc(100dvh-9rem)] min-h-[28rem] overflow-hidden rounded-panel border border-border bg-background"
    >
      {graphQuery.status === 'error' ? (
        <div role="alert" className="flex h-full flex-col items-center justify-center gap-3 text-center">
          <p className="text-sm text-destructive">{graphQuery.errorMessage}</p>
          <button
            type="button"
            onClick={() => void refreshGraph()}
            className="rounded-lg border px-3 py-1.5 text-xs text-foreground hover:bg-accent"
          >
            {t.common.retry}
          </button>
        </div>
      ) : graphQuery.status === 'loading' && graphQuery.data === null ? (
        <p role="status" className="flex h-full items-center justify-center text-sm text-muted-foreground">
          {t.graph.loading}
        </p>
      ) : isEmpty ? (
        <div className="flex h-full w-full items-center justify-center px-4">
          <div className="flex flex-col items-center gap-3 text-center text-muted-foreground">
            <Waypoints className="size-10 opacity-40" strokeWidth={1.25} aria-hidden="true" />
            <h1 className="text-lg font-medium text-foreground">{t.graph.emptyTitle}</h1>
            <div className="max-w-sm text-sm">
              <p>{t.graph.emptyDescription}</p>
              <p className="mt-1 text-xs">{t.graph.emptyHint}</p>
            </div>
          </div>
        </div>
      ) : (
        <GraphCanvas nodes={nodes} chains={chains} selectedNodeId={selectedNodeId} onSelectNode={(id) => void selectNode(id)} />
      )}

      <div className="absolute right-2 top-2 z-20 flex max-w-[calc(100%-1rem)] flex-col items-end gap-2">
        {buildControls}
      </div>
      {!isEmpty ? (
        <div className="absolute left-3 top-3 z-10 flex max-w-[60%] flex-col items-start gap-2">
          <div className={`${CHROME} px-3 py-1.5 text-xs tabular-nums text-muted-foreground`}>
            {nodes.length} {t.graph.countNodes} · {chains.length} {t.graph.countChains}
          </div>
          <TagBar tags={tagList} active={activeTag} onPick={setActiveTag} />
        </div>
      ) : null}

      {selectedNodeId && !isEmpty ? (
        <NodeCard
          state={nodeState}
          detail={nodeDetail?.id === selectedNodeId ? nodeDetail : null}
          error={nodeError}
          chains={chains}
          labels={labels}
          onSelectNode={(id) => void selectNode(id)}
          onClose={() => setSelectedNodeId(null)}
        />
      ) : null}

      {chainsOpen ? (
        <ChainTable
          nodes={nodes}
          chains={chains}
          onSelectNode={(id) => void selectNode(id)}
          onClose={() => setChainsOpen(false)}
        />
      ) : null}

      {confirmDeleteOpen ? (
        <DeleteGraphDialog
          busy={isDeleting}
          failure={deleteError}
          tag={activeTag}
          onClose={() => {
            setConfirmDeleteOpen(false);
            setDeleteError(null);
          }}
          onConfirm={() => void handleDelete()}
        />
      ) : null}
    </section>
  );
}
