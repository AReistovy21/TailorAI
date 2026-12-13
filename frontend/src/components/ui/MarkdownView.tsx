// Restyled with the LearnHarness prose class `.lh-prose` (AGPL-3.0, Amos Blomqvist, github.com/amosblomqvist/learnharness); see NOTICE.md.
import { Fragment, useEffect, useState, type ReactNode } from 'react';
import katex from 'katex';
import 'katex/dist/katex.min.css';
import { resolveWikiImage } from '@/features/files/wikiImages';
import { MermaidDiagram } from './MermaidDiagram';

function renderKatex(expr: string, displayMode: boolean): string {
  return katex.renderToString(expr, {
    displayMode,
    throwOnError: false,
    trust: false,
  });
}

interface MarkdownViewProps {
  content: string;
  emptyText?: string;
  className?: string;
}

function isSafeHref(href: string): boolean {
  const trimmed = href.trim().toLowerCase();
  return (
    trimmed.startsWith('http://') ||
    trimmed.startsWith('https://') ||
    (trimmed.startsWith('/') && !trimmed.startsWith('//'))
  );
}

/** Obsidian embed `![[name.png|alt]]`: the image is looked up by name among the user's files; not found, the raw text stays. */
function WikiImage({ name, alt }: { name: string; alt: string }) {
  const [src, setSrc] = useState<string | null>(null);
  useEffect(() => {
    let live = true;
    void resolveWikiImage(name).then((url) => {
      if (live) setSrc(url);
    });
    return () => {
      live = false;
    };
  }, [name]);
  if (!src) return <>{`![[${name}${alt ? `|${alt}` : ''}]]`}</>;
  const width = /^(\d+)(?:x\d+)?$/.exec(alt)?.[1];
  return (
    <img
      src={src}
      alt={alt}
      style={width ? { width: `${width}px` } : undefined}
      className="my-2 max-w-full rounded-lg"
    />
  );
}

function renderInline(text: string): ReactNode[] {
  const tokens: ReactNode[] = [];
  const pattern =
    /(!\[\[[^\]|\n]+(?:\|[^\]\n]*)?\]\]|!\[[^\]]*\]\(\/(?!\/)[^)\s]*\)|\$\$[^$\n]+\$\$|\$(?!\s)(?:[^$\\\n]|\\.)+?(?<!\s)\$|`[^`]+`|\*\*[^*]+\*\*|\*[^*]+\*|\[[^\]]+\]\([^)]+\))/g;
  let lastIndex = 0;
  let match: RegExpExecArray | null;
  let key = 0;

  while ((match = pattern.exec(text)) !== null) {
    if (match.index > lastIndex) {
      tokens.push(text.slice(lastIndex, match.index));
    }

    const token = match[0];
    if (token.startsWith('$$') && token.endsWith('$$') && token.length > 4) {
      const html = renderKatex(token.slice(2, -2).trim(), true);
      tokens.push(
        <span
          key={key++}
          className="inline-block align-middle"
          dangerouslySetInnerHTML={{ __html: html }}
        />,
      );
    } else if (token.startsWith('$') && token.endsWith('$') && token.length > 2) {
      const html = renderKatex(token.slice(1, -1), false);
      tokens.push(<span key={key++} dangerouslySetInnerHTML={{ __html: html }} />);
    } else if (token.startsWith('`') && token.endsWith('`')) {
      tokens.push(
        <code
          key={key++}
          className="rounded bg-muted px-1.5 py-0.5 font-mono text-sm text-foreground"
        >
          {token.slice(1, -1)}
        </code>,
      );
    } else if (token.startsWith('**') && token.endsWith('**')) {
      tokens.push(
        <strong key={key++}>
          {token.slice(2, -2)}
        </strong>,
      );
    } else if (token.startsWith('*') && token.endsWith('*')) {
      tokens.push(
        <em key={key++}>
          {token.slice(1, -1)}
        </em>,
      );
    } else if (token.startsWith('![[')) {
      const [name = '', alt = ''] = token.slice(3, -2).split('|');
      tokens.push(<WikiImage key={key++} name={name.trim()} alt={alt} />);
    } else if (token.startsWith('![')) {
      const close = token.indexOf('](');
      tokens.push(
        <img key={key++} src={token.slice(close + 2, -1)} alt={token.slice(2, close)} className="my-2 max-w-full rounded-lg" />,
      );
    } else if (token.startsWith('[')) {
      const closeBracket = token.indexOf('](');
      if (closeBracket !== -1) {
        const label = token.slice(1, closeBracket);
        const href = token.slice(closeBracket + 2, -1);
        if (isSafeHref(href)) {
          tokens.push(
            <a
              key={key++}
              href={href}
              target={href.startsWith('http') ? '_blank' : undefined}
              rel={href.startsWith('http') ? 'noopener noreferrer' : undefined}
              className="text-foreground underline decoration-foreground/50 underline-offset-2 hover:decoration-foreground"
            >
              {label}
            </a>,
          );
        } else {
          tokens.push(label);
        }
      } else {
        tokens.push(token);
      }
    }

    lastIndex = pattern.lastIndex;
  }

  if (lastIndex < text.length) {
    tokens.push(text.slice(lastIndex));
  }

  return tokens;
}

export function MarkdownView({ content, emptyText, className = '' }: MarkdownViewProps) {
  const trimmed = content.trim();
  if (!trimmed) {
    return emptyText ? (
      <p className={`text-xs italic text-muted-foreground ${className}`}>{emptyText}</p>
    ) : null;
  }

  const lines = content.replace(/\r\n/g, '\n').split('\n');
  const blocks: ReactNode[] = [];
  let i = 0;
  let blockKey = 0;

  while (i < lines.length) {
    const line = lines[i] ?? '';

    if (line.trim().startsWith('$$')) {
      const trimmedLine = line.trim();
      if (trimmedLine.length > 4 && trimmedLine.endsWith('$$')) {
        const expr = trimmedLine.slice(2, -2).trim();
        blocks.push(
          <div
            key={blockKey++}
            className="overflow-x-auto py-1"
            dangerouslySetInnerHTML={{ __html: renderKatex(expr, true) }}
          />,
        );
        i += 1;
        continue;
      }

      const mathLines: string[] = [];
      const firstRest = trimmedLine.slice(2).trim();
      if (firstRest) {
        mathLines.push(firstRest);
      }
      i += 1;
      while (i < lines.length) {
        const current = lines[i] ?? '';
        const currentTrimmed = current.trim();
        if (currentTrimmed === '$$') {
          i += 1;
          break;
        }
        if (currentTrimmed.endsWith('$$')) {
          mathLines.push(currentTrimmed.slice(0, -2).trim());
          i += 1;
          break;
        }
        mathLines.push(current);
        i += 1;
      }
      blocks.push(
        <div
          key={blockKey++}
          className="overflow-x-auto py-1"
          dangerouslySetInnerHTML={{ __html: renderKatex(mathLines.join('\n').trim(), true) }}
        />,
      );
      continue;
    }

    if (line.trim().startsWith('```')) {
      const lang = line.trim().slice(3).trim().split(/\s+/)[0] ?? '';
      const codeLines: string[] = [];
      i += 1;
      while (i < lines.length && !(lines[i] ?? '').trim().startsWith('```')) {
        codeLines.push(lines[i] ?? '');
        i += 1;
      }
      if (i < lines.length) {
        i += 1;
      }
      if (lang === 'mermaid') {
        blocks.push(<MermaidDiagram key={blockKey++} source={codeLines.join('\n')} />);
        continue;
      }
      blocks.push(
        <div key={blockKey++} className="overflow-hidden rounded-lg border bg-background">
          {lang ? <div className="border-b px-3 py-1 font-mono text-xs text-muted-foreground">{lang}</div> : null}
          <pre className="overflow-x-auto p-3 font-mono text-sm leading-relaxed text-foreground">
            <code>{codeLines.join('\n')}</code>
          </pre>
        </div>,
      );
      continue;
    }

    if (!line.trim()) {
      i += 1;
      continue;
    }

    if (/^---+$|^\*\*\*+$/.test(line.trim())) {
      blocks.push(<hr key={blockKey++} className="border-border" />);
      i += 1;
      continue;
    }

    const headingMatch = /^(#{1,4})\s+(.*)$/.exec(line);
    if (headingMatch) {
      const level = headingMatch[1]?.length ?? 1;
      const text = headingMatch[2] ?? '';
      const headingClasses =
        level === 1
          ? 'font-title text-2xl'
          : level === 2
            ? 'font-title text-xl'
            : 'font-title text-lg';
      const Tag = level === 1 ? 'h1' : level === 2 ? 'h2' : level === 3 ? 'h3' : 'h4';
      blocks.push(
        <Tag key={blockKey++} className={headingClasses}>
          {renderInline(text)}
        </Tag>,
      );
      i += 1;
      continue;
    }

    if (line.trimStart().startsWith('> ')) {
      const quoteLines: string[] = [];
      while (i < lines.length && (lines[i] ?? '').trimStart().startsWith('> ')) {
        quoteLines.push((lines[i] ?? '').trimStart().slice(2));
        i += 1;
      }
      blocks.push(
        <blockquote
          key={blockKey++}
          className="rounded-lg border border-border/60 bg-muted/30 px-4 py-3 text-muted-foreground"
        >
          {quoteLines.map((q, idx) => (
            <Fragment key={idx}>
              {idx > 0 ? <br /> : null}
              {renderInline(q)}
            </Fragment>
          ))}
        </blockquote>,
      );
      continue;
    }

    if (/^\s*[-*]\s+/.test(line)) {
      const items: string[] = [];
      while (i < lines.length && /^\s*[-*]\s+/.test(lines[i] ?? '')) {
        items.push((lines[i] ?? '').replace(/^\s*[-*]\s+/, ''));
        i += 1;
      }
      blocks.push(
        <ul key={blockKey++} className="list-disc space-y-1">
          {items.map((item, idx) => (
            <li key={idx}>{renderInline(item)}</li>
          ))}
        </ul>,
      );
      continue;
    }

    if (/^\s*\d+\.\s+/.test(line)) {
      const items: string[] = [];
      while (i < lines.length && /^\s*\d+\.\s+/.test(lines[i] ?? '')) {
        items.push((lines[i] ?? '').replace(/^\s*\d+\.\s+/, ''));
        i += 1;
      }
      blocks.push(
        <ol key={blockKey++} className="list-decimal space-y-1">
          {items.map((item, idx) => (
            <li key={idx}>{renderInline(item)}</li>
          ))}
        </ol>,
      );
      continue;
    }

    const paraLines: string[] = [];
    while (
      i < lines.length &&
      (lines[i] ?? '').trim() !== '' &&
      !/^(#{1,4})\s+/.test(lines[i] ?? '') &&
      !(lines[i] ?? '').trim().startsWith('```') &&
      !(lines[i] ?? '').trim().startsWith('$$') &&
      !(lines[i] ?? '').trimStart().startsWith('> ') &&
      !/^\s*[-*]\s+/.test(lines[i] ?? '') &&
      !/^\s*\d+\.\s+/.test(lines[i] ?? '')
    ) {
      paraLines.push(lines[i] ?? '');
      i += 1;
    }

    blocks.push(
      <p key={blockKey++}>
        {paraLines.map((pLine, idx) => (
          <Fragment key={idx}>
            {idx > 0 ? <br /> : null}
            {renderInline(pLine)}
          </Fragment>
        ))}
      </p>,
    );
  }

  return <div className={`lh-prose space-y-3 break-words ${className}`}>{blocks}</div>;
}
