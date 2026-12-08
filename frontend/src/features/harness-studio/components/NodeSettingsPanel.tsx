import { ArrowLeft, FileText } from 'lucide-react';
import { useEffect, useState } from 'react';
import { useT } from '@/lib/i18n';
import { cn } from '@/lib/utils';
import {
  composedFilesFor,
  DEFAULT_MAX_MINUTES,
  isSafeNodeId,
  MAX_AGENT_MINUTES,
  MAX_LOOP_ITERATIONS,
  MAX_TITLE_CHARS,
  parseArgsJson,
  ROLE_PATTERN,
  updateNodeConfig,
} from '../nodeConfig';
import type { WorkflowNode } from '../schemas';

export interface NodeSettingsPanelProps {
  node: WorkflowNode;
  otherNodeIds: readonly string[];
  onChange: (updated: WorkflowNode) => void;
  onOpenNodeFile: (nodeId: string) => void;
  onBack: () => void;
  onValidityChange?: (nodeId: string, invalid: boolean) => void;
}

function describedBy(...ids: Array<string | false | null | undefined>): string | undefined {
  const joined = ids.filter(Boolean).join(' ');
  return joined || undefined;
}

function parseBoundedInt(raw: string, max: number): { valid: boolean; value: number | undefined } {
  const trimmed = raw.trim();
  if (trimmed === '') return { valid: true, value: undefined };
  if (!/^\d+$/.test(trimmed)) return { valid: false, value: undefined };
  const num = Number(trimmed);
  if (!Number.isInteger(num) || num < 1 || num > max) return { valid: false, value: undefined };
  return { valid: true, value: num };
}

const LABEL = 'block text-[11px] font-semibold uppercase tracking-wider text-accent';
const FIELD =
  'quant-glass-inset mt-1 w-full px-3 py-2 text-xs text-ink placeholder:text-faint focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent';
const BUTTON =
  'inline-flex h-8 items-center justify-center gap-1.5 rounded-control border border-white/20 bg-white/10 px-3 text-xs font-semibold text-ink hover:opacity-90 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent';

export function NodeSettingsPanel({ node, otherNodeIds, onChange, onOpenNodeFile, onBack, onValidityChange }: NodeSettingsPanelProps) {
  const t = useT();
  const ns = t.studio.nodeSettings;
  const typeTitle = t.studio.workspace.nodes[node.type].title;

  const [roleDraft, setRoleDraft] = useState(() => (typeof node.config.role === 'string' ? node.config.role : ''));
  const [taskDraft, setTaskDraft] = useState(() => (typeof node.config.task === 'string' ? node.config.task : ''));
  const [maxMinutesDraft, setMaxMinutesDraft] = useState(() =>
    typeof node.config.maxMinutes === 'number' ? String(node.config.maxMinutes) : '',
  );
  const [expressionDraft, setExpressionDraft] = useState(() =>
    typeof node.config.expression === 'string' ? node.config.expression : '',
  );
  const [maxIterDraft, setMaxIterDraft] = useState(() =>
    typeof node.config.maxIterations === 'number' ? String(node.config.maxIterations) : '',
  );
  const [exitDraft, setExitDraft] = useState(() => (typeof node.config.exit === 'string' ? node.config.exit : ''));
  const [argsDraft, setArgsDraft] = useState(() => JSON.stringify(node.config.args ?? {}, null, 2));
  const [argsError, setArgsError] = useState<string | null>(null);

  useEffect(() => {
    setRoleDraft(typeof node.config.role === 'string' ? node.config.role : '');
    setTaskDraft(typeof node.config.task === 'string' ? node.config.task : '');
    setMaxMinutesDraft(typeof node.config.maxMinutes === 'number' ? String(node.config.maxMinutes) : '');
    setExpressionDraft(typeof node.config.expression === 'string' ? node.config.expression : '');
    setMaxIterDraft(typeof node.config.maxIterations === 'number' ? String(node.config.maxIterations) : '');
    setExitDraft(typeof node.config.exit === 'string' ? node.config.exit : '');
    setArgsDraft(JSON.stringify(node.config.args ?? {}, null, 2));
    setArgsError(null);
    // Reset local drafts only when switching to a different node.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [node.id]);

  const roleTrimmed = roleDraft.trim();
  const roleInvalid = roleTrimmed.length > 0 && !ROLE_PATTERN.test(roleTrimmed);
  const taskError =
    taskDraft.trim().length === 0
      ? ns.taskRequired
      : taskDraft.startsWith('@')
        ? ns.taskNoAt
        : null;
  const maxMinutesParsed = parseBoundedInt(maxMinutesDraft, MAX_AGENT_MINUTES);
  const maxMinutesInvalid = !maxMinutesParsed.valid;
  const expressionInvalid = expressionDraft.trim().length === 0;
  const maxIterParsed = parseBoundedInt(maxIterDraft, MAX_LOOP_ITERATIONS);
  const maxIterInvalid = !maxIterParsed.valid;
  const exitInvalid = exitDraft.trim().length === 0;

  const hasInvalidFields =
    node.type === 'agent'
      ? roleInvalid || taskError !== null || maxMinutesInvalid
      : node.type === 'router'
        ? expressionInvalid
        : node.type === 'loop'
          ? maxIterInvalid || exitInvalid
          : node.type === 'tool' || node.type === 'plugin'
            ? argsError !== null
            : false;

  useEffect(() => {
    onValidityChange?.(node.id, hasInvalidFields);
    return () => {
      onValidityChange?.(node.id, false);
    };
  }, [node.id, hasInvalidFields, onValidityChange]);

  const pluginId = typeof node.config.pluginId === 'string' ? node.config.pluginId : null;
  const tool = typeof node.config.tool === 'string' ? node.config.tool : null;
  const composedFiles = composedFilesFor(node);
  const safeNodeId = isSafeNodeId(node.id);

  function handleArgsChange(raw: string) {
    setArgsDraft(raw);
    const parsed = parseArgsJson(raw);
    if (!parsed.ok) {
      setArgsError(ns.argsErrors[parsed.reason]);
      return;
    }
    setArgsError(null);
    onChange(updateNodeConfig(node, { args: parsed.value }));
  }

  return (
    <aside aria-label={ns.heading} className="quant-glass-panel flex min-h-0 flex-col gap-3 rounded-[28px] p-4">
      <div className="flex items-start justify-between gap-2">
        <div className="min-w-0">
          <h2 className="truncate text-sm font-semibold text-ink">{ns.heading}</h2>
          <p className="truncate font-mono text-[11px] text-muted">
            {node.id} · {typeTitle}
          </p>
        </div>
        <button
          type="button"
          onClick={onBack}
          aria-label={ns.back}
          title={ns.back}
          className="shrink-0 rounded-control border border-white/15 bg-white/5 p-1.5 text-muted hover:text-ink focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent"
        >
          <ArrowLeft className="h-4 w-4" aria-hidden="true" />
        </button>
      </div>

      <div className="min-h-0 space-y-3 overflow-y-auto pr-0.5">
        <div>
          <label htmlFor="node-set-title" className={LABEL}>
            {ns.titleLabel}
          </label>
          <input
            id="node-set-title"
            name="nodeTitle"
            type="text"
            autoComplete="off"
            maxLength={MAX_TITLE_CHARS}
            value={node.title}
            placeholder={typeTitle}
            onChange={(e) => onChange({ ...node, title: e.target.value })}
            className={FIELD}
          />
        </div>

        <div>
          <label htmlFor="node-set-onerror" className={LABEL}>
            {ns.onErrorLabel}
          </label>
          <select
            id="node-set-onerror"
            name="onError"
            value={node.onError}
            onChange={(e) => onChange({ ...node, onError: e.target.value === 'continue' ? 'continue' : 'fail' })}
            className={cn(FIELD, 'bg-surface text-ink')}
          >
            <option value="fail">{ns.onErrorFail}</option>
            <option value="continue">{ns.onErrorContinue}</option>
          </select>
        </div>

        {node.type === 'agent' ? (
          <>
            <div>
              <label htmlFor="node-set-role" className={LABEL}>
                {ns.roleLabel}
              </label>
              <input
                id="node-set-role"
                name="role"
                type="text"
                autoComplete="off"
                spellCheck={false}
                maxLength={100}
                value={roleDraft}
                placeholder={ns.rolePlaceholder}
                aria-invalid={roleInvalid ? 'true' : undefined}
                aria-describedby={describedBy('node-set-role-hint', roleInvalid && 'node-set-role-error')}
                onChange={(e) => {
                  const raw = e.target.value;
                  setRoleDraft(raw);
                  const trimmed = raw.trim();
                  if (trimmed === '') {
                    onChange(updateNodeConfig(node, { role: undefined }));
                  } else if (ROLE_PATTERN.test(trimmed)) {
                    onChange(updateNodeConfig(node, { role: trimmed }));
                  }
                }}
                className={cn(FIELD, 'font-mono', roleInvalid && 'border-rose-400')}
              />
              <p id="node-set-role-hint" className="mt-1 text-[11px] text-faint">
                {ns.roleHint}
              </p>
              {roleInvalid ? (
                <p id="node-set-role-error" role="alert" className="mt-1 text-[11px] text-danger">
                  {ns.roleInvalid}
                </p>
              ) : null}
            </div>

            <div>
              <label htmlFor="node-set-task" className={LABEL}>
                {ns.taskLabel}
              </label>
              <textarea
                id="node-set-task"
                name="task"
                rows={4}
                value={taskDraft}
                placeholder={ns.taskPlaceholder}
                aria-invalid={taskError ? 'true' : undefined}
                aria-describedby={describedBy(
                  'node-set-task-hint',
                  otherNodeIds.length > 0 && 'node-set-task-nodes',
                  taskError && 'node-set-task-error',
                )}
                onChange={(e) => {
                  const raw = e.target.value;
                  setTaskDraft(raw);
                  if (raw.trim().length > 0 && !raw.startsWith('@')) {
                    onChange(updateNodeConfig(node, { task: raw }));
                  }
                }}
                className={cn(FIELD, 'leading-relaxed', taskError && 'border-rose-400')}
              />
              <p id="node-set-task-hint" className="mt-1 text-[11px] text-faint">
                {ns.taskHint}
              </p>
              {otherNodeIds.length > 0 ? (
                <p id="node-set-task-nodes" className="mt-1 break-words font-mono text-[11px] text-muted">
                  {ns.otherNodesLabel}: {otherNodeIds.join(', ')}
                </p>
              ) : null}
              {taskError ? (
                <p id="node-set-task-error" role="alert" className="mt-1 text-[11px] text-danger">
                  {taskError}
                </p>
              ) : null}
            </div>

            <div>
              <label htmlFor="node-set-max-minutes" className={LABEL}>
                {ns.maxMinutesLabel}
              </label>
              <input
                id="node-set-max-minutes"
                name="maxMinutes"
                type="number"
                inputMode="numeric"
                min={1}
                max={MAX_AGENT_MINUTES}
                value={maxMinutesDraft}
                placeholder={String(DEFAULT_MAX_MINUTES)}
                aria-invalid={maxMinutesInvalid ? 'true' : undefined}
                aria-describedby={describedBy('node-set-max-minutes-hint', maxMinutesInvalid && 'node-set-max-minutes-error')}
                onChange={(e) => {
                  const raw = e.target.value;
                  setMaxMinutesDraft(raw);
                  const parsed = parseBoundedInt(raw, MAX_AGENT_MINUTES);
                  if (parsed.valid) {
                    onChange(updateNodeConfig(node, { maxMinutes: parsed.value }));
                  }
                }}
                className={cn(FIELD, 'tabular-nums', maxMinutesInvalid && 'border-rose-400')}
              />
              <p id="node-set-max-minutes-hint" className="mt-1 text-[11px] text-faint">
                {ns.maxMinutesHint}
              </p>
              {maxMinutesInvalid ? (
                <p id="node-set-max-minutes-error" role="alert" className="mt-1 text-[11px] text-danger">
                  {ns.maxMinutesInvalid}
                </p>
              ) : null}
            </div>
          </>
        ) : null}

        {node.type === 'router' ? (
          <div>
            <label htmlFor="node-set-expr" className={LABEL}>
              {ns.expressionLabel}
            </label>
            <input
              id="node-set-expr"
              name="expression"
              type="text"
              autoComplete="off"
              spellCheck={false}
              value={expressionDraft}
              placeholder={ns.expressionPlaceholder}
              aria-invalid={expressionInvalid ? 'true' : undefined}
              aria-describedby={describedBy('node-set-expr-hint', expressionInvalid && 'node-set-expr-error')}
              onChange={(e) => {
                const raw = e.target.value;
                setExpressionDraft(raw);
                if (raw.trim().length > 0) {
                  onChange(updateNodeConfig(node, { expression: raw }));
                }
              }}
              className={cn(FIELD, 'font-mono', expressionInvalid && 'border-rose-400')}
            />
            <p id="node-set-expr-hint" className="mt-1 text-[11px] text-faint">
              {ns.expressionHint}
            </p>
            {expressionInvalid ? (
              <p id="node-set-expr-error" role="alert" className="mt-1 text-[11px] text-danger">
                {ns.expressionRequired}
              </p>
            ) : null}
          </div>
        ) : null}

        {node.type === 'loop' ? (
          <>
            <div>
              <label htmlFor="node-set-max-iter" className={LABEL}>
                {ns.maxIterationsLabel}
              </label>
              <input
                id="node-set-max-iter"
                name="maxIterations"
                type="number"
                inputMode="numeric"
                min={1}
                max={MAX_LOOP_ITERATIONS}
                value={maxIterDraft}
                aria-invalid={maxIterInvalid ? 'true' : undefined}
                aria-describedby={describedBy(maxIterInvalid && 'node-set-max-iter-error')}
                onChange={(e) => {
                  const raw = e.target.value;
                  setMaxIterDraft(raw);
                  const parsed = parseBoundedInt(raw, MAX_LOOP_ITERATIONS);
                  if (parsed.valid) {
                    onChange(updateNodeConfig(node, { maxIterations: parsed.value }));
                  }
                }}
                className={cn(FIELD, 'tabular-nums', maxIterInvalid && 'border-rose-400')}
              />
              {maxIterInvalid ? (
                <p id="node-set-max-iter-error" role="alert" className="mt-1 text-[11px] text-danger">
                  {ns.maxIterationsInvalid}
                </p>
              ) : null}
            </div>
            <div>
              <label htmlFor="node-set-exit" className={LABEL}>
                {ns.exitLabel}
              </label>
              <input
                id="node-set-exit"
                name="exit"
                type="text"
                autoComplete="off"
                spellCheck={false}
                value={exitDraft}
                aria-invalid={exitInvalid ? 'true' : undefined}
                aria-describedby={describedBy(exitInvalid && 'node-set-exit-error')}
                onChange={(e) => {
                  const raw = e.target.value;
                  setExitDraft(raw);
                  if (raw.trim().length > 0) {
                    onChange(updateNodeConfig(node, { exit: raw }));
                  }
                }}
                className={cn(FIELD, 'font-mono', exitInvalid && 'border-rose-400')}
              />
              {exitInvalid ? (
                <p id="node-set-exit-error" role="alert" className="mt-1 text-[11px] text-danger">
                  {ns.exitRequired}
                </p>
              ) : null}
            </div>
          </>
        ) : null}

        {node.type === 'tool' || node.type === 'plugin' ? (
          <>
            {pluginId ? (
              <p className="font-mono text-[11px] text-muted">
                {pluginId}
                {tool ? ` / ${tool}` : ''}
              </p>
            ) : null}
            <div>
              <label htmlFor="node-set-args" className={LABEL}>
                {ns.argsLabel}
              </label>
              <textarea
                id="node-set-args"
                name="args"
                rows={5}
                spellCheck={false}
                value={argsDraft}
                aria-invalid={argsError ? 'true' : undefined}
                aria-describedby={describedBy(argsError && 'node-set-args-error')}
                onChange={(e) => handleArgsChange(e.target.value)}
                className={cn(FIELD, 'font-mono leading-relaxed', argsError && 'border-rose-400')}
              />
              {argsError ? (
                <p id="node-set-args-error" role="alert" className="mt-1 text-[11px] text-danger">
                  {argsError}
                </p>
              ) : null}
            </div>
          </>
        ) : null}

        {node.type === 'human' ? <p className="text-xs text-faint">{ns.humanHint}</p> : null}

        {node.type === 'trigger' || node.type === 'merge' ? (
          <p className="text-xs text-faint">{ns.noExtraFields}</p>
        ) : null}

        {node.type === 'agent' ? (
          <div className="space-y-2 border-t border-white/10 pt-3">
            <p className="text-[11px] text-muted">
              {ns.composedFiles}: <span className="font-mono text-ink">{composedFiles.join(', ')}</span>
            </p>
            <button
              type="button"
              disabled={!safeNodeId}
              aria-describedby={describedBy(!safeNodeId && 'node-set-unsafe-id-hint')}
              onClick={() => {
                if (safeNodeId) onOpenNodeFile(node.id);
              }}
              className={cn(BUTTON, 'w-full disabled:cursor-not-allowed disabled:opacity-50')}
            >
              <FileText className="h-3.5 w-3.5" aria-hidden="true" />
              {ns.openInstructions}
            </button>
            {!safeNodeId ? (
              <p id="node-set-unsafe-id-hint" className="text-[11px] text-faint">
                {ns.unsafeNodeIdHint}
              </p>
            ) : null}
          </div>
        ) : null}
      </div>
    </aside>
  );
}
