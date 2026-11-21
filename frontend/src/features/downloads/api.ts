import { type JobRead, jobReadSchema } from '@/features/jobs/api';
import { apiRequest } from '@/lib/http';
import {
  type ModelDownloadCreate,
  modelDownloadCreateSchema,
  type ModelDownloadList,
  modelDownloadListSchema,
  type ModelDownloadRead,
  modelDownloadReadSchema,
} from './schemas';

const MAX_PAGE_SIZE = 100;

export async function listModelDownloads(limit = 50, offset = 0): Promise<ModelDownloadList> {
  const query = new URLSearchParams({ limit: String(limit), offset: String(offset) });
  return apiRequest(`/api/lab/models/downloads?${query.toString()}`, modelDownloadListSchema, {
    method: 'GET',
    headers: { Accept: 'application/json' },
  });
}

/**
 * Loads downloaded models page by page (the API caps a page at 100) up to `cap` items.
 * `total` is the server count, so the caller can tell the user when the list is cut.
 */
export async function listAllModelDownloads(cap = 500): Promise<ModelDownloadList> {
  const items: ModelDownloadList['items'] = [];
  let total = 0;
  while (items.length < cap) {
    const page = await listModelDownloads(
      Math.min(MAX_PAGE_SIZE, cap - items.length),
      items.length,
    );
    items.push(...page.items);
    total = page.total;
    if (page.items.length === 0 || items.length >= total) {
      break;
    }
  }
  return { items, total };
}

export async function startModelDownload(input: ModelDownloadCreate): Promise<JobRead> {
  const payload = modelDownloadCreateSchema.parse(input);
  return apiRequest('/api/lab/models/downloads', jobReadSchema, {
    method: 'POST',
    headers: { Accept: 'application/json', 'Content-Type': 'application/json' },
    body: JSON.stringify(payload),
  });
}

export async function getModelDownload(downloadId: string): Promise<ModelDownloadRead> {
  return apiRequest(
    `/api/lab/models/downloads/${encodeURIComponent(downloadId)}`,
    modelDownloadReadSchema,
    { method: 'GET', headers: { Accept: 'application/json' } },
  );
}
