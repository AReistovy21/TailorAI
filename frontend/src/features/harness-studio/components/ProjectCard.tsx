import { Link } from 'react-router-dom';
import { useT } from '@/lib/i18n';
import { cn } from '@/lib/utils';
import type { Project } from '../schemas';

export interface ProjectCardProps {
  project: Project;
  profileName: string | null;
  pluginNames: Record<string, string>;
}

export function ProjectCard({ project, profileName, pluginNames }: ProjectCardProps) {
  const t = useT();
  const running = project.status === 'running';
  const enabled = project.plugins.filter((p) => p.enabled);

  return (
    <Link
      to={`/harness/studio/${project.id}`}
      className={cn(
        'quant-glass-panel flex flex-col gap-3 rounded-[28px] p-5 transition-colors hover:border-white/30 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent',
        running && 'border-accent/60',
      )}
    >
      <span className="flex items-center justify-between gap-3">
        <span className="flex min-w-0 items-center gap-2.5">
          <span
            aria-hidden="true"
            className={cn('h-2 w-2 shrink-0 rounded-full', running ? 'bg-emerald-400' : 'bg-faint')}
          />
          <span className="truncate text-sm font-semibold text-ink">{project.name}</span>
        </span>
        <span className={cn('shrink-0 text-xs', running ? 'text-emerald-300' : 'text-muted')}>
          {running ? t.studio.hub.statusRunning : t.studio.hub.statusIdle}
        </span>
      </span>
      <span className="flex items-center gap-2 text-xs text-muted">
        <span className="truncate">{profileName ?? t.studio.hub.noProfile}</span>
        {project.source ? (
          <span data-testid="source-chip" className="quant-glass-inset shrink-0 rounded-full px-2.5 py-0.5 text-[11px] text-ink">
            {t.studio.wizard.sourceKinds[project.source.kind]}
          </span>
        ) : null}
      </span>
      <span className="flex min-h-7 flex-wrap items-center gap-1.5">
        {enabled.length === 0 ? (
          <span className="text-xs text-faint">{t.studio.hub.noPlugins}</span>
        ) : (
          enabled.map((p) => (
            <span key={p.pluginId} className="quant-glass-inset rounded-full px-3 py-1 text-xs text-ink">
              {pluginNames[p.pluginId] ?? p.pluginId}
            </span>
          ))
        )}
      </span>
      <span className="mt-1 border-t border-border pt-3 text-xs text-muted">
        {t.studio.hub.updatedPrefix} <time dateTime={project.updatedAt}>{new Date(project.updatedAt).toLocaleDateString()}</time>
      </span>
    </Link>
  );
}
