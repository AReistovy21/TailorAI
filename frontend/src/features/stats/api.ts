import { z } from 'zod';
import { apiRequest } from '@/lib/http';

const dayCount = z.object({ date: z.string(), count: z.number().int() });
const hardCard = z.object({
  id: z.string(),
  front: z.string(),
  areaFolderId: z.string().nullable().optional(),
  againCount: z.number().int(),
  reviews: z.number().int(),
});
const topic = z.object({
  tag: z.string(),
  cards: z.number().int(),
  reviews: z.number().int(),
  accuracy: z.number(),
  lowData: z.boolean(),
  overdue: z.number().int(),
  examAvg: z.number().nullable().optional(),
});
const area = z.object({
  areaFolderId: z.string().nullable().optional(),
  name: z.string(),
  cards: z.number().int(),
  reviews: z.number().int(),
  accuracy: z.number(),
  lowData: z.boolean(),
  newCards: z.number().int(),
  learning: z.number().int(),
  mature: z.number().int(),
  examScores: z.array(z.object({ examId: z.string(), date: z.string(), score: z.number() })),
  nextExamDate: z.string().nullable().optional(),
  readiness: z.number().nullable().optional(),
  topics: z.array(topic),
});
const reasonCode = z.enum(['low_accuracy', 'overdue', 'weak_exam', 'exam_soon', 'never_reviewed']);
const focusItem = z.object({
  areaFolderId: z.string().nullable().optional(),
  areaName: z.string(),
  tag: z.string(),
  priority: z.number(),
  confidence: z.enum(['low', 'ok']),
  reasons: z.array(z.object({ code: reasonCode, value: z.number() })),
});

export const studyStatsSchema = z.object({
  overview: z.object({
    totalCards: z.number().int(),
    dueNow: z.number().int(),
    dueNext7: z.array(dayCount),
    reviewsLast30: z.array(dayCount),
    streakDays: z.number().int(),
    newCards: z.number().int(),
    learning: z.number().int(),
    mature: z.number().int(),
  }),
  areas: z.array(area),
  hardCards: z.array(hardCard),
  focus: z.array(focusItem),
});
export type StudyStats = z.infer<typeof studyStatsSchema>;
export type AreaStat = z.infer<typeof area>;
export type FocusItem = z.infer<typeof focusItem>;
export type HardCard = z.infer<typeof hardCard>;

const fromExamSchema = z.object({ created: z.number().int(), items: z.array(hardCard) });
export type FromExamResult = z.infer<typeof fromExamSchema>;

export function getStudyStats(areaFolderId?: string): Promise<StudyStats> {
  const q = areaFolderId ? `?areaFolderId=${encodeURIComponent(areaFolderId)}` : '';
  return apiRequest(`/api/lab/stats/study${q}`, studyStatsSchema, { method: 'GET', headers: { Accept: 'application/json' } });
}

export function createFlashcardsFromExam(examId: string): Promise<FromExamResult> {
  return apiRequest(`/api/lab/exams/${encodeURIComponent(examId)}/flashcards`, fromExamSchema, {
    method: 'POST',
    headers: { Accept: 'application/json' },
  });
}
