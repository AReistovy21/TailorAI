import { useCallback, useEffect, useState } from 'react';
import { Loader2, Network, Trash2, X } from 'lucide-react';
import { Link, useNavigate } from 'react-router-dom';
import { JobProgressCard } from '@/features/jobs/components/JobProgressCard';
import { useJobStream } from '@/features/jobs/hooks/useJobStream';
import { listNotes } from '@/features/notes/api';
import { ApiError } from '@/lib/http';
import { mapDomainErrorMessage, useT } from '@/lib/i18n';
import { useLabQuery } from '@/lib/useLabQuery';
import {
  buildGraph,
  deleteGraph,
  getGraph,
  getGraphNode,
  type ChainRead,
  type NodeDetail,
  type NodeRead,
} from '../api';
import { GraphCanvas } from './GraphCanvas';

export function GraphPage() {
  const t = useT();
  const navigate = useNavigate();

  const graphQuery = useLabQuery(
    useCallback(() => getGraph(), []),
    t.errors.forbidden,
    t.graph.loadError,
  );
  const notesQuery = useLabQuery(
    useCallback(() => listNotes(100, 0), []),
    t.errors.forbidden,
    t.exams.notesLoadError,
  );

  const [showNotePicker, setShowNotePicker] = useState(false);
  const [selectedNoteIds, setSelectedNoteIds] = useState<string[]>([]);
  const [isStartingBuild, setIsStartingBuild] = useState(false);
  const [buildError, setBuildError] = useState<string | null>(null);
  const [aiNotConfigured, setAiNotConfigured] = useState(false);

  const [activeJobId, setActiveJobId] = useState<string | null>(null);
  const stream = useJobStream(activeJobId);

  const [selectedChain, setSelectedChain] = useState<ChainRead | null>(null);
  const [selectedNodeId, setSelectedNodeId] = useState<string | null>(null);
  const [nodeDetail, setNodeDetail] = useState<NodeDetail | null>(null);
  const [nodeDetailState, setNodeDetailState] = useState<'idle' | 'loading' | 'ready' | 'error'>(
    'idle',
  );
  const [nodeDetailError, setNodeDetailError] = useState<string | null>(null);

  const [confirmDeleteOpen, setConfirmDeleteOpen] = useState(false);
  const [isDeleting, setIsDeleting] = useState(false);
  const [deleteError, setDeleteError] = useState<string | null>(null);

  const refreshGraph = graphQuery.refresh;
  useEffect(() => {
    if (stream.isComplete && activeJobId) {
      void refreshGraph();
    }
  }, [stream.isComplete, activeJobId, refreshGraph]);

  const toggleNote = (noteId: string) => {
    setSelectedNoteIds((prev) =>
      prev.includes(noteId) ? prev.filter((id) => id !== noteId) : [...prev, noteId],
    );
  };

  const handleBuild = async () => {
    setBuildError(null);
    setAiNotConfigured(false);
    setIsStartingBuild(true);
    try {
      const job = await buildGraph(selectedNoteIds.length > 0 ? selectedNoteIds : null);
      setActiveJobId(job.id);
    } catch (error) {
      if (error instanceof ApiError && error.status === 401) {
        navigate('/login', { replace: true });
        return;
      }
      if (error instanceof ApiError && error.code === 'ai_not_configured') {
        setAiNotConfigured(true);
      } else {
        setBuildError(mapDomainErrorMessage(error, t, t.graph.buildError));
      }
    } finally {
      setIsStartingBuild(false);
    }
  };

  const handleSelectNode = async (node: NodeRead) => {
    setSelectedNodeId(node.id);
    setNodeDetailState('loading');
    setNodeDetailError(null);
    try {
      const detail = await getGraphNode(node.id);
      setNodeDetail(detail);
      setNodeDetailState('ready');
    } catch (error) {
      if (error instanceof ApiError && error.status === 401) {
        navigate('/login', { replace: true });
        return;
      }
      setNodeDetailError(mapDomainErrorMessage(error, t, t.graph.panel.loadError));
      setNodeDetailState('error');
    }
  };

  const handleDelete = async () => {
    setDeleteError(null);
    setIsDeleting(true);
    try {
      await deleteGraph();
      setConfirmDeleteOpen(false);
      setSelectedNodeId(null);
      setNodeDetail(null);
      setNodeDetailState('idle');
      setSelectedChain(null);
      await refreshGraph();
    } catch (error) {
      if (error instanceof ApiError && error.status === 401) {
        navigate('/login', { replace: true });
        return;
      }
      setDeleteError(mapDomainErrorMessage(error, t, t.graph.deleteError));
    } finally {
      setIsDeleting(false);
    }
  };

  const isJobRunning =
    activeJobId !== null && !stream.isComplete && !stream.isError && stream.status !== 'cancelled';

  const nodes = graphQuery.data?.nodes ?? [];
  const chains = graphQuery.data?.chains ?? [];
  const notes = notesQuery.data?.items ?? [];

  const connectedChains = nodeDetail
    ? chains.filter((c) => nodeDetail.chainIds.includes(c.id))
    : [];

  return (
    <section aria-labelledby="graph-heading" className="space-y-6">
      <header className="flex flex-wrap items-start justify-between gap-4">
        <div className="space-y-1">
          <h1 id="graph-heading" className="text-xl font-semibold text-ink">
            {t.graph.heading}
          </h1>
          <p className="text-[13px] text-muted-foreground">{t.graph.subtitle}</p>
        </div>

        <div className="flex flex-wrap items-center gap-2">
          <button
            type="button"
            disabled={isStartingBuild || isJobRunning}
            onClick={() => void handleBuild()}
            className="inline-flex items-center gap-2 rounded-control bg-primary px-3.5 py-2 text-[13px] font-semibold text-primary-foreground transition-opacity hover:opacity-90 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring disabled:opacity-50"
          >
            {isStartingBuild || isJobRunning ? (
              <>
                <Loader2 className="h-4 w-4 animate-spin motion-reduce:animate-none" aria-hidden="true" />
                <span>{t.graph.buildingButton}</span>
              </>
            ) : (
              <span>{t.graph.buildButton}</span>
            )}
          </button>

          {nodes.length > 0 ? (
            confirmDeleteOpen ? (
              <div className="flex items-center gap-2">
                <button
                  type="button"
                  disabled={isDeleting}
                  onClick={() => void handleDelete()}
                  className="rounded-control bg-danger px-3 py-2 text-[12.5px] font-semibold text-ink focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring"
                >
                  {isDeleting ? t.graph.deletingButton : t.graph.confirmDeleteAction}
                </button>
                <button
                  type="button"
                  disabled={isDeleting}
                  onClick={() => setConfirmDeleteOpen(false)}
                  className="rounded-control border border-borderRaised bg-raised px-3 py-2 text-[12.5px] text-muted-foreground hover:text-ink focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring"
                >
                  {t.graph.cancelDelete}
                </button>
              </div>
            ) : (
              <button
                type="button"
                onClick={() => setConfirmDeleteOpen(true)}
                className="inline-flex items-center gap-1.5 rounded-control border border-borderRaised bg-raised px-3 py-2 text-[13px] font-medium text-ink hover:border-danger hover:text-danger focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring"
              >
                <Trash2 className="h-4 w-4" aria-hidden="true" />
                <span>{t.graph.deleteButton}</span>
              </button>
            )
          ) : null}
        </div>
      </header>

      <div className="rounded-panel border border-border bg-surface p-4 space-y-3">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <button
            type="button"
            aria-expanded={showNotePicker}
            onClick={() => setShowNotePicker((prev) => !prev)}
            className="text-[13px] font-medium text-foreground underline underline-offset-2 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring"
          >
            {t.graph.selectNotesToggle}
          </button>
          <span className="text-[12px] text-muted-foreground tabular-nums">
            {selectedNoteIds.length > 0
              ? `${selectedNoteIds.length} ${t.graph.selectedNotesCount}`
              : t.graph.allNotesHint}
          </span>
        </div>

        {showNotePicker ? (
          notes.length === 0 ? (
            <p className="text-[12.5px] text-muted-foreground">{t.exams.notesEmpty}</p>
          ) : (
            <div className="grid max-h-40 grid-cols-1 gap-2 overflow-y-auto rounded-field border border-border bg-page p-3 sm:grid-cols-2">
              {notes.map((note) => (
                <label
                  key={note.id}
                  className="flex cursor-pointer items-center gap-2 rounded-control px-2 py-1 text-[13px] text-ink hover:bg-surface"
                >
                  <input
                    type="checkbox"
                    checked={selectedNoteIds.includes(note.id)}
                    onChange={() => toggleNote(note.id)}
                    className="h-4 w-4 rounded border-borderRaised bg-raised text-foreground focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring"
                  />
                  <span className="truncate">{note.title}</span>
                </label>
              ))}
            </div>
          )
        ) : null}

        {aiNotConfigured ? (
          <div
            role="alert"
            className="flex flex-wrap items-center justify-between gap-3 rounded-field border border-warn/40 bg-warn/10 px-4 py-3 text-[13px] text-ink"
          >
            <span>{t.graph.aiNotConfiguredPrefix}</span>
            <Link
              to="/settings"
              className="font-semibold text-foreground underline underline-offset-2 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring"
            >
              {t.graph.aiNotConfiguredLink}
            </Link>
          </div>
        ) : null}

        {buildError ? (
          <p role="alert" className="text-[13px] text-danger">
            {buildError}
          </p>
        ) : null}

        {deleteError ? (
          <p role="alert" className="text-[13px] text-danger">
            {deleteError}
          </p>
        ) : null}
      </div>

      {activeJobId ? (
        <div className="space-y-3">
          <JobProgressCard
            jobId={activeJobId}
            status={stream.status}
            progress={stream.progress}
            message={stream.message}
            bytesPerSecond={stream.bytesPerSecond}
            etaSeconds={stream.etaSeconds}
            error={stream.error}
            isLoading={stream.isLoading}
            isComplete={stream.isComplete}
            isError={stream.isError}
            isEmpty={stream.isEmpty}
          />
          {stream.logs.length > 0 ? (
            <div className="rounded-panel border border-border bg-surface p-4 space-y-2">
              <h2 className="text-xs font-semibold text-muted-foreground">{t.graph.logsHeading}</h2>
              <ul className="max-h-40 space-y-1 overflow-y-auto font-mono text-xs text-ink">
                {stream.logs.map((entry) => (
                  <li key={entry.seq} className="break-words">
                    {entry.line}
                  </li>
                ))}
              </ul>
            </div>
          ) : null}
        </div>
      ) : null}

      {graphQuery.status === 'error' ? (
        <div role="alert" className="rounded-panel border border-border bg-surface p-5 space-y-3">
          <p className="text-[13px] text-danger">{graphQuery.errorMessage}</p>
          <button
            type="button"
            onClick={() => void refreshGraph()}
            className="rounded-control border border-borderRaised bg-raised px-3 py-1.5 text-[13px] text-ink focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring"
          >
            {t.common.retry}
          </button>
        </div>
      ) : graphQuery.status === 'loading' && graphQuery.data === null ? (
        <p role="status" className="text-[13px] text-muted-foreground">
          {t.graph.loading}
        </p>
      ) : nodes.length === 0 ? (
        <div className="rounded-panel border border-border bg-surface p-8 text-center space-y-2">
          <Network className="mx-auto h-7 w-7 text-muted-foreground" aria-hidden="true" />
          <h2 className="text-sm font-semibold text-ink">{t.graph.emptyTitle}</h2>
          <p className="text-[13px] text-muted-foreground">{t.graph.emptyDescription}</p>
        </div>
      ) : (
        <div className="grid grid-cols-1 gap-5 lg:grid-cols-[minmax(0,1fr)_320px]">
          <div className="min-w-0 space-y-3">
            <GraphCanvas
              nodes={nodes}
              chains={chains}
              selectedNodeId={selectedNodeId}
              selectedChainId={selectedChain?.id ?? null}
              onSelectNode={(node) => void handleSelectNode(node)}
              onSelectChain={(chain) => setSelectedChain(chain)}
            />

            <div className="rounded-panel border border-border bg-surface p-4 space-y-1.5">
              <p className="text-[11.5px] font-medium text-muted-foreground">
                {t.graph.chainJustificationLabel}
              </p>
              {selectedChain ? (
                <p className="text-[13px] text-ink">{selectedChain.justification}</p>
              ) : (
                <p className="text-[13px] text-muted-foreground">
                  {chains.length > 0 ? t.graph.clickEdgeHint : t.graph.noChains}
                </p>
              )}
            </div>
          </div>

          <aside
            aria-label={t.graph.panel.heading}
            className="rounded-panel border border-border bg-surface p-4 space-y-4 self-start"
          >
            <div className="flex items-center justify-between gap-2">
              <h2 className="text-sm font-semibold text-ink">{t.graph.panel.heading}</h2>
              {selectedNodeId ? (
                <button
                  type="button"
                  aria-label={t.graph.panel.closeAria}
                  onClick={() => {
                    setSelectedNodeId(null);
                    setNodeDetail(null);
                    setNodeDetailState('idle');
                  }}
                  className="rounded p-1 text-muted-foreground hover:text-ink focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring"
                >
                  <X className="h-4 w-4" aria-hidden="true" />
                </button>
              ) : null}
            </div>

            {nodeDetailState === 'idle' ? (
              <p className="text-[13px] text-muted-foreground">{t.graph.emptyDescription}</p>
            ) : nodeDetailState === 'loading' ? (
              <p role="status" className="text-[13px] text-muted-foreground">
                {t.graph.panel.loading}
              </p>
            ) : nodeDetailState === 'error' ? (
              <p role="alert" className="text-[13px] text-danger">
                {nodeDetailError}
              </p>
            ) : nodeDetail ? (
              <div className="space-y-4">
                <p className="text-[13.5px] font-medium text-ink">{nodeDetail.text}</p>

                <div className="rounded-field border border-border bg-page p-3 space-y-1">
                  <p className="text-[11px] font-medium text-muted-foreground">{t.graph.panel.quoteLabel}</p>
                  <blockquote className="text-[12.5px] italic text-ink">
                    {nodeDetail.quote}
                  </blockquote>
                </div>

                <div className="space-y-2">
                  <p className="text-[11.5px] font-medium text-muted-foreground">
                    {t.graph.panel.sourcesLabel}
                  </p>
                  <ul className="space-y-2">
                    {nodeDetail.sources.map((src) => (
                      <li
                        key={`${src.noteId}:${src.quote}`}
                        className="rounded-field border border-border bg-page p-2.5 space-y-1"
                      >
                        <Link
                          to={`/notes/${src.noteId}`}
                          className="block truncate text-[12.5px] font-medium text-foreground underline underline-offset-2 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring"
                        >
                          {src.noteTitle}
                        </Link>
                        <p className="text-[12px] text-muted-foreground">{src.quote}</p>
                      </li>
                    ))}
                  </ul>
                </div>

                <div className="space-y-2">
                  <p className="text-[11.5px] font-medium text-muted-foreground">
                    {t.graph.panel.chainsLabel}
                  </p>
                  {connectedChains.length === 0 ? (
                    <p className="text-[12px] text-muted-foreground">{t.graph.noChains}</p>
                  ) : (
                    <ul className="space-y-1.5">
                      {connectedChains.map((chain) => (
                        <li
                          key={chain.id}
                          className="rounded-field border border-border bg-page p-2.5 text-[12px] text-ink"
                        >
                          {chain.justification}
                        </li>
                      ))}
                    </ul>
                  )}
                </div>
              </div>
            ) : null}
          </aside>
        </div>
      )}
    </section>
  );
}
