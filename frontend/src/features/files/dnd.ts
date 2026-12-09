import { fileKindSchema, type FileKind } from './api';

export const DRAG_MIME = 'application/x-tailor-file';

export type DropVerdict = 'ok' | 'self' | 'descendant' | 'same';

/** `targetAncestorIds` are the ids of the folders above the target (not the target itself). */
export function canDrop(dragged: { id: string; parentId: string | null }, targetId: string | null, targetAncestorIds: string[]): DropVerdict {
  if (targetId === dragged.id) return 'self';
  if (targetAncestorIds.includes(dragged.id)) return 'descendant';
  if (targetId === dragged.parentId) return 'same';
  return 'ok';
}

export const encodeDragPayload = (p: { id: string; kind: FileKind }): string => JSON.stringify(p);

export function parseDragPayload(raw: string): { id: string; kind: FileKind } | null {
  try {
    const v: unknown = JSON.parse(raw);
    if (typeof v !== 'object' || v === null) return null;
    const { id, kind } = v as Record<string, unknown>;
    const k = fileKindSchema.safeParse(kind);
    return typeof id === 'string' && id !== '' && k.success ? { id, kind: k.data } : null;
  } catch {
    return null;
  }
}

export function dropFileKind(file: { name: string; type: string }): 'pdf' | 'md' | 'image' | null {
  const name = file.name.toLowerCase();
  if (name.endsWith('.pdf')) return 'pdf';
  if (name.endsWith('.md')) return 'md';
  return file.type.startsWith('image/') ? 'image' : null;
}

export type MenuId = 'newFolder' | 'newDocument' | 'uploadPdf' | 'importVault' | 'refresh' | 'open' | 'rename' | 'move' | 'download' | 'delete' | 'visibility';

export function menuItemIds(target: { kind: FileKind } | null): MenuId[] {
  if (!target) return ['newFolder', 'newDocument', 'uploadPdf', 'importVault', 'refresh'];
  return target.kind === 'folder' ? ['open', 'rename', 'move', 'visibility', 'delete'] : ['open', 'rename', 'move', 'visibility', 'download', 'delete'];
}

export function clampMenuPosition(x: number, y: number, w: number, h: number, vw: number, vh: number, margin = 8): { x: number; y: number } {
  return { x: Math.max(margin, Math.min(x, vw - w - margin)), y: Math.max(margin, Math.min(y, vh - h - margin)) };
}
