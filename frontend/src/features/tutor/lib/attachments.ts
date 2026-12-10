// Pure rules of the research attachments (files and folders of the user's Files attached to a plan).
import type { FileRead } from '@/features/files/api';
import type { ResearchAttachment, ResearchPlan } from '../api';

export const MAX_ATTACHMENTS = 20;

/** The backend allows changes in these states; while running or done the list is read-only. */
export const canEditAttachments = (status: ResearchPlan['status']): boolean =>
  status === 'draft' || status === 'approved' || status === 'failed' || status === 'cancelled';

export const isSelectable = (f: Pick<FileRead, 'kind'>): boolean => f.kind === 'folder' || f.kind === 'md' || f.kind === 'pdf';

export const fromEntry = (f: FileRead): ResearchAttachment => ({
  entryId: f.id,
  kind: f.kind === 'folder' ? 'folder' : 'file',
  name: f.name,
  path: f.relPath,
  missing: false,
});

/** Adds the entry, or removes it when already selected; adding past the limit changes nothing. */
export function toggleSelection(list: ResearchAttachment[], item: ResearchAttachment, max = MAX_ATTACHMENTS): ResearchAttachment[] {
  if (list.some((a) => a.entryId === item.entryId)) return list.filter((a) => a.entryId !== item.entryId);
  return list.length >= max ? list : [...list, item];
}

export const removeAttachment = (list: ResearchAttachment[], entryId: string): ResearchAttachment[] => list.filter((a) => a.entryId !== entryId);

export const attachmentIds = (list: ResearchAttachment[]): string[] => list.map((a) => a.entryId);
