// Derived from LearnHarness (AGPL-3.0, Amos Blomqvist, github.com/amosblomqvist/learnharness) components/md-blocks.tsx; see NOTICE.md.
// Ported: copy corner, code fence, key-idea callout, prose table, display math, strong. Not ported: mermaid, plugin code blocks, session overlay.
import {
  cloneElement,
  isValidElement,
  useEffect,
  useRef,
  useState,
  type ComponentProps,
  type ReactNode,
} from 'react';
import { CheckIcon, CopyIcon } from 'lucide-react';
import { CodeBlock, extractTableDataFromElement, tableDataToMarkdown, useIsCodeFenceIncomplete } from 'streamdown';
import type { ExtraProps } from 'streamdown';
import { useT } from '@/lib/i18n';
import { cn } from '@/lib/utils';

async function copyText(text: string): Promise<boolean> {
  try {
    await navigator.clipboard.writeText(text);
    return true;
  } catch {
    return false;
  }
}

/** A small muted copy icon for a block's top-right corner, revealed on hover of the `group/md` wrapper. */
export function CopyCorner({ getText, label, className }: { getText: () => string; label: string; className?: string }) {
  const [copied, setCopied] = useState(false);
  const timerRef = useRef<number | undefined>(undefined);
  useEffect(() => () => window.clearTimeout(timerRef.current), []);
  return (
    <span className={cn('relative inline-flex', className)}>
      <button
        type="button"
        aria-label={label}
        data-testid="md-copy"
        className="flex size-6 items-center justify-center rounded-md text-muted-foreground/70 opacity-0 transition-opacity hover:bg-accent hover:text-foreground focus-visible:opacity-100 group-hover/md:opacity-100"
        onClick={() => {
          void copyText(getText()).then((ok) => {
            if (!ok) return;
            setCopied(true);
            window.clearTimeout(timerRef.current);
            timerRef.current = window.setTimeout(() => setCopied(false), 1500);
          });
        }}
      >
        {copied ? <CheckIcon className="size-3.5" /> : <CopyIcon className="size-3.5" />}
      </button>
    </span>
  );
}

function codeSource(children: ReactNode): string {
  if (typeof children === 'string') return children;
  if (typeof children === 'number') return String(children);
  if (isValidElement(children)) {
    const inner = (children.props as { children?: ReactNode }).children;
    if (typeof inner === 'string') return inner;
  }
  return '';
}

export function MarkdownCode(props: ComponentProps<'code'> & ExtraProps) {
  const t = useT();
  const incomplete = useIsCodeFenceIncomplete();
  const { children, className, node, ...rest } = props;
  void node;

  if (!('data-block' in props)) {
    return (
      <code
        className={cn('rounded px-1.5 py-0.5 font-mono text-sm text-(--lh-ink-code)', className)}
        data-streamdown="inline-code"
        {...rest}
      >
        {children}
      </code>
    );
  }

  const language = /language-([^\s]+)/.exec(className ?? '')?.[1] ?? '';
  const source = codeSource(children);
  return (
    <div className="group/md relative" data-testid="md-code">
      <CopyCorner className="absolute top-1.5 right-2 z-10" getText={() => source} label={t.tutor.copyCode} />
      <CodeBlock code={source} language={language} className={className} isIncomplete={incomplete} />
    </div>
  );
}

/** GitHub-style alert markers: all five boxed identically, the literal marker line never leaks as text. */
const ALERT_MARKER_RE = /^\[!(note|tip|important|warning|caution)\][ \t]*(?:\n|$)/i;

export interface ParsedAlert {
  kind: string;
  children: ReactNode;
}

const significant = (c: ReactNode) =>
  c !== null && c !== undefined && c !== '' && !(typeof c === 'string' && c.trim() === '');

function markdownTag(el: React.ReactElement): string | null {
  if (typeof el.type === 'string') return el.type;
  const node = (el.props as { node?: { tagName?: string } }).node;
  return node?.tagName ?? null;
}

export function parseAlertMarker(children: ReactNode): ParsedAlert | null {
  const list = Array.isArray(children) ? children : [children];
  const para = list.find(significant);
  if (!isValidElement(para) || markdownTag(para) !== 'p') return null;
  const inner = (para.props as { children?: ReactNode }).children;
  const innerList = Array.isArray(inner) ? inner : [inner];
  const lead = innerList.find(significant);
  if (typeof lead !== 'string') return null;
  const match = ALERT_MARKER_RE.exec(lead);
  if (!match) return null;
  const kind = match[1]!.toLowerCase();
  const stripped = lead.slice(match[0].length);
  const leadIdxInner = innerList.indexOf(lead);
  const hasFollowing = innerList.some((c, i) => i > leadIdxInner && significant(c));
  let rebuiltPara: ReactNode = null;
  if (stripped.trim() !== '' || hasFollowing) {
    let rest = innerList.map((c) => (c === lead ? (stripped === '' ? null : stripped) : c));
    if (stripped === '') {
      while (rest.length && (rest[0] === null || (isValidElement(rest[0]) && markdownTag(rest[0]) === 'br'))) {
        rest = rest.slice(1);
      }
    }
    rebuiltPara = cloneElement(para, {}, ...rest);
  }
  const leadIdx = list.indexOf(para);
  return { kind, children: [...list.slice(0, leadIdx), ...(rebuiltPara ? [rebuiltPara] : []), ...list.slice(leadIdx + 1)] };
}

/** The key-idea callout: sharp corners, a strong stroke, no background, no label, hugging its text. */
export function MarkdownBlockquote(props: ComponentProps<'blockquote'> & ExtraProps) {
  const { children, node, ...rest } = props;
  void node;
  const alert = parseAlertMarker(children);
  if (!alert) {
    return (
      <blockquote
        {...rest}
        className="my-4 border-l-4 border-muted-foreground/30 pl-4 text-muted-foreground italic"
        data-streamdown="blockquote"
      >
        {children}
      </blockquote>
    );
  }
  return (
    <div
      data-testid="md-callout"
      data-alert-kind={alert.kind}
      className="my-4 w-fit max-w-full border border-line-strong px-4 py-3 [&> :first-child]:mt-0 [&> :last-child]:mb-0"
    >
      {alert.children}
    </div>
  );
}

export function MarkdownTable(props: ComponentProps<'table'> & ExtraProps) {
  const t = useT();
  const { children, node, ...rest } = props;
  void node;
  const ref = useRef<HTMLTableElement>(null);
  return (
    <div className="group/md relative my-4" data-testid="md-table">
      <CopyCorner
        className="absolute top-1 right-1 z-10"
        label={t.tutor.copyTable}
        getText={() => (ref.current ? tableDataToMarkdown(extractTableDataFromElement(ref.current)) : '')}
      />
      <div className="overflow-x-auto">
        <table ref={ref} className="w-full border-collapse" data-streamdown="table" {...rest}>
          {children}
        </table>
      </div>
    </div>
  );
}

/** KaTeX display equations are a span.katex-display: the corner copies the TeX from the MathML annotation. */
export function MathDisplay(props: ComponentProps<'span'> & ExtraProps) {
  const t = useT();
  const { children, className, node, ...rest } = props;
  void node;
  const ref = useRef<HTMLSpanElement>(null);
  if (!className?.includes('katex-display')) {
    return (
      <span className={className} {...rest}>
        {children}
      </span>
    );
  }
  return (
    <span className="group/md relative z-0 block" data-testid="md-math">
      <CopyCorner
        className="absolute top-0 right-0 z-10"
        label={t.tutor.copyEquation}
        getText={() => ref.current?.querySelector('annotation[encoding="application/x-tex"]')?.textContent ?? ''}
      />
      <span ref={ref} className={className} {...rest}>
        {children}
      </span>
    </span>
  );
}

/** Bold as the real element so the `.lh-prose strong` token rule applies. */
export function MarkdownStrong(props: ComponentProps<'strong'> & ExtraProps) {
  const { children, className, node, ...rest } = props;
  void node;
  return (
    <strong data-streamdown="strong" className={className} {...rest}>
      {children}
    </strong>
  );
}

export const mdComponents = {
  code: MarkdownCode,
  table: MarkdownTable,
  span: MathDisplay,
  strong: MarkdownStrong,
  blockquote: MarkdownBlockquote,
};
