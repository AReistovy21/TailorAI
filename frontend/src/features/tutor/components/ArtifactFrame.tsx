// Runs a model-written HTML page in a sandboxed iframe, only after the user clicks run. Security-sensitive:
// sandbox is exactly "allow-scripts" (never allow-same-origin), no postMessage, CSP injected in the srcdoc.
import { Maximize2, Minimize2 } from 'lucide-react';
import { useEffect, useRef, useState } from 'react';
import { Button } from '@/components/ui/button';
import { Tooltip } from '@/components/ui/tooltip';
import { useT } from '@/lib/i18n';
import { ARTIFACT_MAX_CHARS, buildSrcDoc } from '../lib/artifacts';

export function ArtifactFrame({ html }: { html: string }) {
  const t = useT();
  const [running, setRunning] = useState(false);
  const [showCode, setShowCode] = useState(false);
  const [enlarged, setEnlarged] = useState(false);
  const rootRef = useRef<HTMLDivElement>(null);
  const tooLarge = html.length > ARTIFACT_MAX_CHARS;

  // Same container, only CSS changes: the iframe is never re-mounted, so its running state survives.
  useEffect(() => {
    if (!enlarged) return;
    const onKey = (e: KeyboardEvent) => {
      if (e.key === 'Escape') setEnlarged(false);
    };
    const prevOverflow = document.body.style.overflow;
    document.body.style.overflow = 'hidden';
    document.addEventListener('keydown', onKey);
    rootRef.current?.querySelector<HTMLButtonElement>('[data-enlarge]')?.focus();
    return () => {
      document.body.style.overflow = prevOverflow;
      document.removeEventListener('keydown', onKey);
      rootRef.current?.querySelector<HTMLButtonElement>('[data-enlarge]')?.focus();
    };
  }, [enlarged]);

  const enlargeLabel = enlarged ? t.tutor.artifactShrink : t.tutor.artifactEnlarge;
  return (
    <div
      ref={rootRef}
      data-enlarged={enlarged}
      className={
        enlarged
          ? 'fixed inset-0 z-[100] flex flex-col gap-2 bg-black/80 p-3 backdrop-blur-sm'
          : 'flex flex-col gap-2 rounded-lg border border-border p-3'
      }
    >
      <div className={enlarged ? 'flex flex-wrap items-center gap-2 rounded-md bg-background p-2' : 'flex flex-wrap items-center gap-2'}>
        {!tooLarge ? (
          <Button type="button" size="sm" onClick={() => setRunning((r) => !r)}>
            {running ? t.tutor.artifactStop : t.tutor.artifactRun}
          </Button>
        ) : null}
        {!tooLarge ? (
          <Button type="button" size="sm" variant="outline" onClick={() => setShowCode((s) => !s)}>
            {t.tutor.artifactShowCode}
          </Button>
        ) : null}
        <Tooltip label={enlargeLabel} side="left" className="ml-auto">
          <Button
            data-enlarge=""
            type="button"
            size="sm"
            variant="outline"
            aria-label={enlargeLabel}
            aria-pressed={enlarged}
            onClick={() => setEnlarged((e) => !e)}
          >
            {enlarged ? <Minimize2 className="h-4 w-4" aria-hidden /> : <Maximize2 className="h-4 w-4" aria-hidden />}
          </Button>
        </Tooltip>
      </div>
      {tooLarge ? (
        <p role="alert" className="text-xs text-destructive">
          {t.tutor.artifactTooLarge}
        </p>
      ) : null}
      {running && !tooLarge ? (
        <iframe
          title={t.tutor.artifactTitle}
          sandbox="allow-scripts"
          srcDoc={buildSrcDoc(html)}
          tabIndex={0}
          className={enlarged ? 'min-h-0 w-full flex-1 rounded-md bg-white' : 'h-96 w-full resize-y overflow-auto rounded-md border border-border bg-white'}
        />
      ) : null}
      {showCode || tooLarge ? (
        <pre className="max-h-96 overflow-auto rounded-md bg-muted p-3 text-xs">
          <code>{html}</code>
        </pre>
      ) : null}
    </div>
  );
}
