import { apiRequest } from '@/lib/http';
import {
  type InstalledEngine,
  installedEngineListSchema,
  type InstalledEngineList,
  installedEngineSchema,
  type LocalEngineUploadInput,
} from './schemas';

export async function listInstalledEngines(): Promise<InstalledEngineList> {
  return apiRequest('/api/lab/engine-manager/installed', installedEngineListSchema, {
    method: 'GET',
    headers: { Accept: 'application/json' },
  });
}

export async function uploadLocalEngine(input: LocalEngineUploadInput): Promise<InstalledEngine> {
  const formData = new FormData();
  formData.append('name', input.name);

  for (const format of input.supportedFormats) {
    formData.append('supportedFormats', format);
  }

  formData.append('presetType', input.presetType);
  formData.append('executable', input.executable);

  if (input.presetType === 'custom') {
    for (const arg of input.customArgs) {
      formData.append('customArgs', arg);
    }
  }

  for (const file of input.files) {
    formData.append('files', file);
  }

  return apiRequest('/api/lab/engine-manager/local/upload', installedEngineSchema, {
    method: 'POST',
    headers: { Accept: 'application/json' },
    body: formData,
  });
}
