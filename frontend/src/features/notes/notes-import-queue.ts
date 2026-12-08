// Queue behaviour modelled on LearnHarness components/notes-import-queue.ts (AGPL-3.0, Amos Blomqvist, github.com/amosblomqvist/learnharness): one request per file, at most 3 in flight, refill on completion; see NOTICE.md.
import type { ImportResult } from './api';

export type ImportRowStatus = 'queued' | 'importing' | 'created' | 'updated' | 'failed';

export interface ImportRow {
  id: number;
  file: File;
  status: ImportRowStatus;
  noteId?: string;
  failure?: { code: string; message: string };
}

export const IMPORT_CONCURRENCY = 3;

/** Turns the single-file server answer into the row's final state. */
export function settleRow(result: ImportResult): Pick<ImportRow, 'status' | 'noteId' | 'failure'> {
  const item = result.items[0];
  if (item) return { status: item.status, noteId: item.noteId };
  const failed = result.failed[0];
  return { status: 'failed', failure: failed ? { code: failed.code, message: failed.message } : { code: 'unknown', message: '' } };
}

/** Runs `worker` on every item with at most `limit` in flight; a failing worker never stops the others. */
export async function runPool<T>(items: readonly T[], limit: number, worker: (item: T) => Promise<void>): Promise<void> {
  let next = 0;
  const lane = async () => {
    while (next < items.length) {
      const item = items[next++] as T;
      await worker(item);
    }
  };
  await Promise.all(Array.from({ length: Math.min(limit, items.length) }, lane));
}
