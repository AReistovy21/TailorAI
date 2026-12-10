import { z } from 'zod';
import type { AiProvider } from '@/features/settings/aiApi';
import { apiFetch, apiRequest, apiRequestVoid, parseErrorResponse } from '@/lib/http';

export const chatSchema = z.object({
  id: z.string(),
  title: z.string(),
  createdAt: z.string(),
  updatedAt: z.string(),
});
export type Chat = z.infer<typeof chatSchema>;

export const chatListSchema = z.object({
  items: z.array(chatSchema),
  total: z.number().int(),
});
export type ChatList = z.infer<typeof chatListSchema>;

export const citationSchema = z.object({
  noteId: z.string(),
  title: z.string(),
});
export type Citation = z.infer<typeof citationSchema>;

export const questionAnswerSchema = z.object({
  questionId: z.string(),
  choice: z.number().int().min(0).nullable(),
  confidence: z.number().int().min(0).max(100),
  thinking: z.string().optional().default(''),
});
export type QuestionAnswer = z.infer<typeof questionAnswerSchema>;

export const questionSchema = z.object({
  id: z.string(),
  prompt: z.string(),
  options: z.array(z.string()),
  answer: questionAnswerSchema.nullable(),
});
export type TutorQuestion = z.infer<typeof questionSchema>;

export const planSchema = z.object({
  planId: z.string(),
  title: z.string(),
  goal: z.string(),
  steps: z.array(z.object({ id: z.string(), question: z.string() })),
  status: z.enum(['draft', 'approved']),
});
export type ResearchPlan = z.infer<typeof planSchema>;
export interface PlanEdit {
  title: string;
  goal: string;
  steps: { question: string }[];
}

export const messageSchema = z.object({
  id: z.string(),
  role: z.enum(['user', 'assistant']),
  content: z.string(),
  citations: z.array(citationSchema),
  question: questionSchema.nullable().optional().default(null),
  plan: planSchema.nullable().optional().default(null),
  createdAt: z.string(),
});
export type Message = z.infer<typeof messageSchema>;

export interface ModelChoice {
  provider: AiProvider;
  model: string;
}

export const EFFORTS = ['low', 'medium', 'high'] as const;
export type Effort = (typeof EFFORTS)[number];

export interface SendTutorMessagePayload {
  content?: string;
  answer?: QuestionAnswer;
  model?: ModelChoice;
  effort?: Effort;
  mode?: 'tutor' | 'explain' | 'research';
}

export const chatDetailSchema = chatSchema.extend({
  messages: z.array(messageSchema),
});
export type ChatDetail = z.infer<typeof chatDetailSchema>;

export async function listChats(limit = 30, offset = 0): Promise<ChatList> {
  return apiRequest(`/api/lab/tutor/chats?limit=${limit}&offset=${offset}`, chatListSchema, {
    method: 'GET',
    headers: { Accept: 'application/json' },
  });
}

export async function createChat(title?: string): Promise<Chat> {
  return apiRequest('/api/lab/tutor/chats', chatSchema, {
    method: 'POST',
    headers: {
      'Content-Type': 'application/json',
      Accept: 'application/json',
    },
    body: JSON.stringify(title ? { title } : {}),
  });
}

export async function getChat(chatId: string): Promise<ChatDetail> {
  return apiRequest(`/api/lab/tutor/chats/${chatId}`, chatDetailSchema, {
    method: 'GET',
    headers: { Accept: 'application/json' },
  });
}

export async function deleteChat(chatId: string): Promise<void> {
  return apiRequestVoid(`/api/lab/tutor/chats/${chatId}`, {
    method: 'DELETE',
    headers: { Accept: 'application/json' },
  });
}

const planUrl = (chatId: string, planId: string) => `/api/lab/tutor/chats/${chatId}/plans/${planId}`;

export async function updatePlan(chatId: string, planId: string, body: PlanEdit): Promise<ResearchPlan> {
  return apiRequest(planUrl(chatId, planId), planSchema, {
    method: 'PUT',
    headers: { 'Content-Type': 'application/json', Accept: 'application/json' },
    body: JSON.stringify(body),
  });
}

export async function approvePlan(chatId: string, planId: string): Promise<ResearchPlan> {
  return apiRequest(`${planUrl(chatId, planId)}/approve`, planSchema, {
    method: 'POST',
    headers: { Accept: 'application/json' },
  });
}

export interface TutorQuestionEvent {
  questionId: string;
  prompt: string;
  options: string[];
}

export interface TutorUsageEvent {
  inputTokens: number;
  outputTokens: number;
}

export interface TutorStreamHandlers {
  onText: (delta: string) => void;
  onTool: (name: string) => void;
  onCitation: (citation: Citation) => void;
  onQuestion?: (question: TutorQuestionEvent) => void;
  onPlan?: (plan: ResearchPlan) => void;
  onUsage?: (usage: TutorUsageEvent) => void;
  onDone: (messageId: string) => void;
  onError: (err: { code: string; message: string }) => void;
}

const textEventSchema = z.object({ delta: z.string() });
const toolEventSchema = z.object({ name: z.string() });
const questionEventSchema = z.object({
  questionId: z.string(),
  prompt: z.string(),
  options: z.array(z.string()),
});
const usageEventSchema = z.object({
  inputTokens: z.number().int().min(0),
  outputTokens: z.number().int().min(0),
});
const doneEventSchema = z.object({ messageId: z.string() });
const errorEventSchema = z.object({ code: z.string(), message: z.string() });

function dispatchSseFrame(frame: string, handlers: TutorStreamHandlers): void {
  const lines = frame.split('\n');
  let eventName = 'message';
  const dataLines: string[] = [];

  for (const rawLine of lines) {
    const line = rawLine.replace(/\r$/, '');
    if (line.startsWith('event:')) {
      eventName = line.slice(6).trim();
    } else if (line.startsWith('data:')) {
      dataLines.push(line.slice(5).trimStart());
    }
  }

  if (dataLines.length === 0) {
    return;
  }

  let payload: unknown;
  try {
    payload = JSON.parse(dataLines.join('\n'));
  } catch {
    return;
  }

  if (eventName === 'text') {
    const parsed = textEventSchema.safeParse(payload);
    if (parsed.success) handlers.onText(parsed.data.delta);
  } else if (eventName === 'tool') {
    const parsed = toolEventSchema.safeParse(payload);
    if (parsed.success) handlers.onTool(parsed.data.name);
  } else if (eventName === 'citation') {
    const parsed = citationSchema.safeParse(payload);
    if (parsed.success) handlers.onCitation(parsed.data);
  } else if (eventName === 'question') {
    const parsed = questionEventSchema.safeParse(payload);
    if (parsed.success) handlers.onQuestion?.(parsed.data);
  } else if (eventName === 'plan') {
    const parsed = planSchema.safeParse(payload);
    if (parsed.success) handlers.onPlan?.(parsed.data);
  } else if (eventName === 'usage') {
    const parsed = usageEventSchema.safeParse(payload);
    if (parsed.success) handlers.onUsage?.(parsed.data);
  } else if (eventName === 'done') {
    const parsed = doneEventSchema.safeParse(payload);
    if (parsed.success) handlers.onDone(parsed.data.messageId);
  } else if (eventName === 'error') {
    const parsed = errorEventSchema.safeParse(payload);
    if (parsed.success) handlers.onError(parsed.data);
  }
}

export async function sendTutorMessage(
  chatId: string,
  payload: SendTutorMessagePayload,
  handlers: TutorStreamHandlers,
  signal?: AbortSignal,
): Promise<void> {
  const response = await apiFetch(`/api/lab/tutor/chats/${chatId}/messages`, {
    method: 'POST',
    headers: {
      'Content-Type': 'application/json',
      Accept: 'text/event-stream',
    },
    body: JSON.stringify(payload),
    signal,
  });

  if (!response.ok) {
    throw await parseErrorResponse(response);
  }

  if (!response.body) {
    return;
  }

  const reader = response.body.getReader();
  const decoder = new TextDecoder('utf-8');
  let buffer = '';

  while (true) {
    const { value, done } = await reader.read();
    if (done) break;

    buffer += decoder.decode(value, { stream: true }).replace(/\r\n/g, '\n');

    let boundary = buffer.indexOf('\n\n');
    while (boundary !== -1) {
      const frame = buffer.slice(0, boundary);
      buffer = buffer.slice(boundary + 2);
      if (frame.trim()) {
        dispatchSseFrame(frame, handlers);
      }
      boundary = buffer.indexOf('\n\n');
    }
  }

  const trailing = buffer + decoder.decode();
  if (trailing.trim()) {
    dispatchSseFrame(trailing, handlers);
  }
}
