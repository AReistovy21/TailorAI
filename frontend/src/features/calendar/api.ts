import { z } from 'zod';
import { apiRequest, apiRequestVoid } from '@/lib/http';

const BASE = '/api/lab/calendar';
const JSON_HEADERS = { 'Content-Type': 'application/json', Accept: 'application/json' };

export const calendarStatusSchema = z.object({
  configured: z.boolean(),
  connected: z.boolean(),
  accountEmail: z.string().nullable().optional(),
});
export type CalendarStatus = z.infer<typeof calendarStatusSchema>;

export const getCalendarStatus = (): Promise<CalendarStatus> =>
  apiRequest(`${BASE}/status`, calendarStatusSchema, { headers: { Accept: 'application/json' } });

export const startCalendarConnect = (): Promise<{ authorizationUrl: string }> =>
  apiRequest(`${BASE}/connect`, z.object({ authorizationUrl: z.string() }), { method: 'POST', headers: JSON_HEADERS });

export const disconnectCalendar = (): Promise<void> => apiRequestVoid(BASE, { method: 'DELETE' });

export const syncCalendar = (): Promise<{ pushed: number; failed: number }> =>
  apiRequest(`${BASE}/sync`, z.object({ pushed: z.number().int(), failed: z.number().int() }), {
    method: 'POST',
    headers: JSON_HEADERS,
  });
