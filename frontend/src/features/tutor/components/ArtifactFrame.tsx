// Runs a model-written HTML page in a sandboxed iframe, only after the user clicks run. Security-sensitive:
// sandbox is exactly "allow-scripts" (never allow-same-origin), no postMessage, CSP injected in the srcdoc.
import { useState } from 'react';
import { Button } from '@/components/ui/button';
import { useT } from '@/lib/i18n';
import { ARTIFACT_MAX_CHARS, buildSrcDoc } from '../lib/artifacts';

export function ArtifactFrame({ html }: { html: string }) {
  const t = useT();
  const [running, setRunning] = useState(false);
  const [showCode, setShowCode] = useState(false);
  const tooLarge = html.length > ARTIFACT_MAX_CHARS;
  return (
    <div className="flex flex-col gap-2 rounded-lg border border-border p-3">
      <div className="flex flex-wrap items-center gap-2">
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
          className="h-96 w-full resize-y overflow-auto rounded-md border border-border bg-white"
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
