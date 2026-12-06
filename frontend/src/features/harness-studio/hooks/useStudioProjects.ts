import { listInferenceProfiles } from '@/features/inference-profiles/api';
import { useLabQuery } from '@/features/machines/hooks/useLabQuery';
import { useT } from '@/lib/i18n';
import { listPlugins, listProjects } from '../api';

const listProfiles = async () => (await listInferenceProfiles(100, 0)).items;

export function useStudioProjects() {
  const t = useT();
  const projects = useLabQuery(listProjects, t.errors.forbidden, t.studio.hub.loadError);
  const plugins = useLabQuery(listPlugins, t.errors.forbidden, t.studio.wizard.pluginsError);
  const profiles = useLabQuery(listProfiles, t.errors.forbidden, t.studio.wizard.profilesError);
  return { projects, plugins, profiles };
}
