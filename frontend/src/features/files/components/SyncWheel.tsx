import { RefreshCw } from 'lucide-react';
import { useCallback, useEffect, useState } from 'react';
import { Button } from '@/components/ui/button';
import { useJobStream } from '@/features/jobs/hooks/useJobStream';
import { getDriveStatus, startDriveSync } from '@/features/settings/driveApi';
import { mapDomainErrorMessage, useT } from '@/lib/i18n';

function SyncWatcher({ jobId, onEnd }: { jobId: string; onEnd: (message: string | null, failed: boolean) => void }) {
  const job = useJobStream(jobId);
  useEffect(() => {
    if (job.isComplete) onEnd(job.message, false);
    else if (job.isError) onEnd(job.error?.message ?? null, true);
  }, [job.isComplete, job.isError, job.message, job.error, onEnd]);
  return null;
}

/** Refresh button: reloads the list and, when Drive is connected with a folder, runs the Drive sync job. */
export function SyncWheel({ onRefresh }: { onRefresh: () => Promise<void> }) {
  const t = useT();
  const [running, setRunning] = useState(false);
  const [jobId, setJobId] = useState<string | null>(null);
  const [line, setLine] = useState<{ text: string; failed: boolean } | null>(null);

  const end = useCallback(
    (message: string | null, failed: boolean) => {
      setJobId(null);
      setRunning(false);
      setLine({ text: failed ? (message ?? t.files.sync.failed) : (message ?? t.files.sync.done), failed });
      void onRefresh();
    },
    [onRefresh, t],
  );

  const click = async () => {
    setRunning(true);
    setLine(null);
    try {
      await onRefresh();
      const status = await getDriveStatus();
      if (status.connected && status.folder) setJobId((await startDriveSync()).jobId);
      else setRunning(false);
    } catch (e) {
      setRunning(false);
      setLine({ text: mapDomainErrorMessage(e, t, t.files.sync.failed), failed: true });
    }
  };

  return (
    <>
      <Button variant="outline" size="sm" aria-label={t.files.refresh} disabled={running} onClick={() => void click()}>
        <RefreshCw className={`size-4 ${running ? 'animate-spin motion-reduce:animate-none' : ''}`} aria-hidden />
      </Button>
      {jobId ? <SyncWatcher jobId={jobId} onEnd={end} /> : null}
      <span role="status" aria-live="polite" className={`text-xs ${line?.failed ? 'text-error' : 'text-muted-foreground'}`}>
        {running && jobId ? t.files.sync.running : (line?.text ?? '')}
      </span>
    </>
  );
}
