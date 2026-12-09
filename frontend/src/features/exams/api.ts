import { z } from 'zod';
import { apiRequest, apiRequestVoid } from '@/lib/http';

export const questionKindSchema = z.enum(['multiple_choice', 'open']);
export type QuestionKind = z.infer<typeof questionKindSchema>;

export const questionSchema = z.object({
  id: z.string(),
  kind: questionKindSchema,
  prompt: z.string(),
  options: z.array(z.string()).nullable(),
  correctIndex: z.number().int().nullable(),
  referenceAnswer: z.string().nullable(),
  answer: z.string().nullable(),
  score: z.number().min(0).max(1).nullable(),
  feedback: z.string().nullable(),
});
export type Question = z.infer<typeof questionSchema>;

export const examSchema = z.object({
  id: z.string(),
  title: z.string(),
  noteIds: z.array(z.string()),
  areaFolderId: z.string().nullable().optional(),
  createdAt: z.string(),
  submittedAt: z.string().nullable(),
  score: z.number().min(0).max(1).nullable(),
});
export type Exam = z.infer<typeof examSchema>;

export const examDetailSchema = examSchema.extend({
  questions: z.array(questionSchema),
});
export type ExamDetail = z.infer<typeof examDetailSchema>;

export const examListSchema = z.object({
  items: z.array(examSchema),
  total: z.number().int(),
});
export type ExamList = z.infer<typeof examListSchema>;

export const examCreateInputSchema = z.object({
  noteIds: z.array(z.string()).min(1).max(10),
  questionCount: z.number().int().min(1).max(20),
  kinds: z.array(questionKindSchema).min(1),
  areaFolderId: z.string().optional(),
  styleIds: z.array(z.string()).max(10).optional(),
});
export type ExamCreateInput = z.infer<typeof examCreateInputSchema>;

export interface ExamAnswerInput {
  questionId: string;
  answer: string;
}

export async function listExams(limit = 50, offset = 0, areaFolderId?: string): Promise<ExamList> {
  const area = areaFolderId ? `&areaFolderId=${encodeURIComponent(areaFolderId)}` : '';
  return apiRequest(`/api/lab/exams?limit=${limit}&offset=${offset}${area}`, examListSchema, {
    method: 'GET',
    headers: { Accept: 'application/json' },
  });
}

export async function createExam(input: ExamCreateInput): Promise<ExamDetail> {
  return apiRequest('/api/lab/exams', examDetailSchema, {
    method: 'POST',
    headers: {
      'Content-Type': 'application/json',
      Accept: 'application/json',
    },
    body: JSON.stringify(input),
  });
}

export async function getExam(examId: string): Promise<ExamDetail> {
  return apiRequest(`/api/lab/exams/${encodeURIComponent(examId)}`, examDetailSchema, {
    method: 'GET',
    headers: { Accept: 'application/json' },
  });
}

export async function deleteExam(examId: string): Promise<void> {
  return apiRequestVoid(`/api/lab/exams/${encodeURIComponent(examId)}`, {
    method: 'DELETE',
    headers: { Accept: 'application/json' },
  });
}

export async function submitExam(
  examId: string,
  answers: ExamAnswerInput[],
): Promise<ExamDetail> {
  return apiRequest(`/api/lab/exams/${encodeURIComponent(examId)}/submit`, examDetailSchema, {
    method: 'POST',
    headers: {
      'Content-Type': 'application/json',
      Accept: 'application/json',
    },
    body: JSON.stringify({ answers }),
  });
}
