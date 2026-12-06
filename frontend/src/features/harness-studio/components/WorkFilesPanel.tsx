import { File, Folder } from 'lucide-react';
import { useCallback } from 'react';
import { GlassPanel } from '@/components/ui/GlassPanel';
import { useLabQuery } from '@/features/machines/hooks/useLabQuery';
import { useT } from '@/lib/i18n';
import { listWorkFiles } from '../api';

export function WorkFilesPanel({ projectId }: { projectId: string }) {
  const t = useT();
  const fetcher = useCallback(() => listWorkFiles(projectId), [projectId]);
  const files = useLabQuery(fetcher, t.errors.forbidden, t.studio.files.error);

  return (
    <GlassPanel className="rounded-[28px]">
      <h2 className="text-sm font-semibold text-ink">{t.studio.files.heading}</h2>
      <p className="mt-1 text-xs text-muted">{t.studio.files.description}</p>
      <div className="mt-4">
        {files.status === 'loading' ? <p className="text-xs text-muted">{t.studio.files.loading}</p> : null}
        {files.status === 'error' ? (
          <p role="alert" className="text-xs text-danger">
            {files.errorMessage}
          </p>
        ) : null}
        {files.data && files.data.items.length === 0 ? <p className="text-xs text-muted">{t.studio.files.empty}</p> : null}
        {files.data && files.data.items.length > 0 ? (
          <ul className="space-y-1.5">
            {files.data.items.map((item) => (
              <li key={item.path} className="flex items-center gap-2 font-mono text-xs text-ink">
                {item.isDir ? <Folder className="h-3.5 w-3.5 text-muted" aria-hidden="true" /> : <File className="h-3.5 w-3.5 text-muted" aria-hidden="true" />}
                <span>{item.path}</span>
                {item.isDir ? null : <span className="text-faint">{item.size} B</span>}
              </li>
            ))}
          </ul>
        ) : null}
        {files.data?.truncated ? <p className="mt-3 text-xs text-amber-300">{t.studio.files.truncated}</p> : null}
      </div>
    </GlassPanel>
  );
}
