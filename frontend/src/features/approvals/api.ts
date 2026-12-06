import { z } from 'zod';
import { apiRequest, apiRequestVoid } from '@/lib/http';

const pendingListSchema = z.object({
  items: z.array(z.object({ email: z.string(), createdAt: z.string() })),
  total: z.number(),
});

export type PendingAccount = z.infer<typeof pendingListSchema>['items'][number];

export async function listPending(): Promise<PendingAccount[]> {
  const res = await apiRequest('/api/auth/admin/pending', pendingListSchema, {
    method: 'GET',
    headers: { Accept: 'application/json' },
  });
  return res.items;
}

export async function approveAccount(email: string): Promise<void> {
  await apiRequestVoid('/api/auth/admin/approve', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ email }),
  });
}
