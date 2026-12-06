import { Plus } from 'lucide-react';
import { useMemo, useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { useT } from '@/lib/i18n';
import { cn } from '@/lib/utils';
import { useStudioProjects } from '../hooks/useStudioProjects';
import { CreateProjectDialog } from './CreateProjectDialog';
import { ProjectCard } from './ProjectCard';
import { RemoteEngineCard } from './RemoteEngineCard';

type Filter = 'all' | 'running';

const BUTTON =
  'inline-flex items-center gap-1.5 rounded-xl bg-accent px-4 py-2 text-xs font-semibold text-page transition-opacity hover:opacity-90 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent';

export function StudioHubPage() {
  const t = useT();
  const navigate = useNavigate();
  const { projects, plugins, profiles } = useStudioProjects();
  const [search, setSearch] = useState('');
  const [filter, setFilter] = useState<Filter>('all');
  const [creating, setCreating] = useState(false);

  const all = useMemo(() => projects.data ?? [], [projects.data]);
  const runningCount = all.filter((p) => p.status === 'running').length;
  const visible = useMemo(() => {
    const q = search.trim().toLowerCase();
    return all.filter((p) => (filter === 'all' || p.status === 'running') && p.name.toLowerCase().includes(q));
  }, [all, search, filter]);

  const pluginNames = useMemo(() => Object.fromEntries((plugins.data ?? []).map((p) => [p.pluginId, p.name])), [plugins.data]);
  const profileNames = useMemo(() => new Map((profiles.data ?? []).map((p) => [p.id, p.name])), [profiles.data]);

  const filters: readonly { id: Filter; label: string; count: number }[] = [
    { id: 'all', label: t.studio.hub.filterAll, count: all.length },
    { id: 'running', label: t.studio.hub.filterRunning, count: runningCount },
  ];

  return (
    <section className="space-y-6">
      <header className="flex items-start justify-between gap-4">
        <div className="space-y-1.5">
          <h1 className="text-balance text-2xl font-semibold tracking-tight text-ink">{t.studio.hub.heading}</h1>
          <p className="text-sm text-muted">{t.studio.hub.subtitle}</p>
        </div>
        <button type="button" className={BUTTON} onClick={() => setCreating(true)}>
          <Plus className="h-3.5 w-3.5" aria-hidden="true" />
          {t.studio.hub.newProject}
        </button>
      </header>

      <RemoteEngineCard />

      <div className="flex flex-wrap items-center gap-3">
        <input
          type="search"
          aria-label={t.studio.hub.searchLabel}
          placeholder={t.studio.hub.searchPlaceholder}
          value={search}
          onChange={(e) => setSearch(e.target.value)}
          className="quant-glass-inset w-full max-w-xs px-3.5 py-2.5 text-xs text-ink placeholder:text-faint focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent"
        />
        <div role="group" aria-label={t.studio.hub.filtersLabel} className="flex gap-2">
          {filters.map((f) => (
            <button
              key={f.id}
              type="button"
              aria-pressed={filter === f.id}
              onClick={() => setFilter(f.id)}
              className={cn(
                'rounded-full border px-3 py-1 text-xs font-medium transition-colors focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent',
                filter === f.id ? 'border-accent/60 bg-accent/15 text-accent' : 'border-white/15 bg-white/5 text-ink hover:border-white/30',
              )}
            >
              {f.label} {f.count}
            </button>
          ))}
        </div>
      </div>

      {projects.status === 'loading' ? <p className="text-sm text-muted">{t.studio.hub.loading}</p> : null}
      {projects.status === 'error' ? (
        <div role="alert" className="quant-glass-inset flex items-center justify-between gap-3 px-4 py-3 text-xs text-danger">
          {t.studio.hub.loadError}
          <button type="button" onClick={() => void projects.refresh()} className="text-ink underline">
            {t.common.retry}
          </button>
        </div>
      ) : null}

      {projects.status === 'ready' ? (
        <>
          {all.length === 0 ? <p className="text-sm text-muted">{t.studio.hub.empty}</p> : null}
          {all.length > 0 && visible.length === 0 ? <p className="text-sm text-muted">{t.studio.hub.noMatch}</p> : null}
          <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-3">
            {visible.map((project) => (
              <ProjectCard
                key={project.id}
                project={project}
                profileName={project.inferenceProfileId ? (profileNames.get(project.inferenceProfileId) ?? null) : null}
                pluginNames={pluginNames}
              />
            ))}
            <button
              type="button"
              onClick={() => setCreating(true)}
              className="flex min-h-40 flex-col items-center justify-center gap-2 rounded-[28px] border border-dashed border-accent/50 text-sm font-medium text-accent transition-colors hover:bg-accent/5 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent"
            >
              <Plus className="h-5 w-5" aria-hidden="true" />
              {t.studio.hub.createCard}
            </button>
          </div>
        </>
      ) : null}

      {creating ? (
        <CreateProjectDialog
          projects={all}
          plugins={plugins.data ?? []}
          pluginsError={plugins.errorMessage}
          profiles={profiles.data ?? []}
          profilesError={profiles.errorMessage}
          onClose={() => setCreating(false)}
          onCreated={(project) => navigate(`/harness/studio/${project.id}`)}
        />
      ) : null}
    </section>
  );
}
