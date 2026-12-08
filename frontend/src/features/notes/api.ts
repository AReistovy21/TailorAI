import { z } from 'zod';
import { apiRequest, apiRequestVoid } from '@/lib/http';

export const sourceKindSchema = z.enum(['manual', 'upload', 'samsung', 'drive']);
export type SourceKind = z.infer<typeof sourceKindSchema>;

export const noteSummarySchema = z.object({
  id: z.string(),
  title: z.string(),
  sourceKind: sourceKindSchema,
  updatedAt: z.string(),
});
export type NoteSummary = z.infer<typeof noteSummarySchema>;

export const noteReadSchema = noteSummarySchema.extend({
  body: z.string(),
  sourceRef: z.string().nullable(),
  createdAt: z.string(),
});
export type NoteRead = z.infer<typeof noteReadSchema>;

export const noteListSchema = z.object({
  items: z.array(noteSummarySchema),
  total: z.number().int(),
});
export type NoteList = z.infer<typeof noteListSchema>;

export const noteCreateInputSchema = z.object({
  title: z.string().trim().min(1).max(200),
  body: z.string().max(200000),
});

export async function listNotes(limit = 20, offset = 0): Promise<NoteList> {
  return apiRequest(`/api/lab/notes?limit=${limit}&offset=${offset}`, noteListSchema, {
    method: 'GET',
    headers: { Accept: 'application/json' },
  });
}

export async function getNote(noteId: string): Promise<NoteRead> {
  return apiRequest(`/api/lab/notes/${noteId}`, noteReadSchema, {
    method: 'GET',
    headers: { Accept: 'application/json' },
  });
}

export async function createNote(input: { title: string; body: string }): Promise<NoteRead> {
  return apiRequest('/api/lab/notes', noteReadSchema, {
    method: 'POST',
    headers: {
      'Content-Type': 'application/json',
      Accept: 'application/json',
    },
    body: JSON.stringify(input),
  });
}

export async function updateNote(
  noteId: string,
  input: { title?: string; body?: string },
): Promise<NoteRead> {
  return apiRequest(`/api/lab/notes/${noteId}`, noteReadSchema, {
    method: 'PUT',
    headers: {
      'Content-Type': 'application/json',
      Accept: 'application/json',
    },
    body: JSON.stringify(input),
  });
}

export async function deleteNote(noteId: string): Promise<void> {
  return apiRequestVoid(`/api/lab/notes/${noteId}`, {
    method: 'DELETE',
    headers: { Accept: 'application/json' },
  });
}

export const importSourceKindSchema = z.enum(['upload', 'samsung']);
export type ImportSourceKind = z.infer<typeof importSourceKindSchema>;

export const importResultSchema = z.object({
  items: z.array(
    z.object({
      fileName: z.string(),
      noteId: z.string(),
      status: z.enum(['created', 'updated']),
    }),
  ),
  failed: z.array(
    z.object({
      fileName: z.string(),
      code: z.string(),
      message: z.string(),
    }),
  ),
});
export type ImportResult = z.infer<typeof importResultSchema>;

export async function importNotes(
  files: File[],
  sourceKind: ImportSourceKind,
): Promise<ImportResult> {
  const formData = new FormData();
  formData.append('sourceKind', sourceKind);
  for (const file of files) {
    formData.append('files', file);
  }
  return apiRequest('/api/lab/notes/import', importResultSchema, {
    method: 'POST',
    headers: { Accept: 'application/json' },
    body: formData,
  });
}
