import { afterEach, describe, expect, it, vi } from 'vitest';
import { en } from '@/lib/i18n/en';
import { it as itDict } from '@/lib/i18n/it';
import { mapDomainErrorMessage } from '@/lib/i18n';
import { ApiError } from '@/lib/http';
import { planSchema, setPlanAttachments, type ResearchAttachment } from '../api';
import { MAX_ATTACHMENTS, attachmentIds, canEditAttachments, removeAttachment, toggleSelection } from './attachments';
import { initialRun, reduceRun } from './research';

const att = (n: number): ResearchAttachment => ({ entryId: `id-${n}`, kind: 'file', name: `n${n}.md`, path: `A/n${n}.md`, missing: false });

describe('attachment selection', () => {
  it('adds and removes by toggling', () => {
    const one = toggleSelection([], att(1));
    expect(attachmentIds(one)).toEqual(['id-1']);
    expect(toggleSelection(one, att(1))).toEqual([]);
  });

  it('stops at 20 selections but still allows removing', () => {
    const full = Array.from({ length: MAX_ATTACHMENTS }, (_, i) => att(i));
    expect(toggleSelection(full, att(99))).toBe(full);
    expect(toggleSelection(full, att(3))).toHaveLength(MAX_ATTACHMENTS - 1);
  });

  it('removing updates the list', () => {
    expect(attachmentIds(removeAttachment([att(1), att(2)], 'id-1'))).toEqual(['id-2']);
  });

  it('is read-only while running or done', () => {
    expect(['draft', 'approved', 'failed', 'cancelled'].every((s) => canEditAttachments(s as never))).toBe(true);
    expect(canEditAttachments('running')).toBe(false);
    expect(canEditAttachments('done')).toBe(false);
  });
});

describe('attachments api', () => {
  afterEach(() => vi.unstubAllGlobals());

  it('defaults the new plan fields for older responses', () => {
    const p = planSchema.parse({ planId: 'p', title: 't', goal: 'g', steps: [], status: 'draft' });
    expect(p.attachments).toEqual([]);
    expect(p.attachmentCount).toBe(0);
  });

  it('PUTs the complete list of ids and returns the plan', async () => {
    const plan = { planId: 'p', title: 't', goal: 'g', steps: [], status: 'draft', attachments: [att(1)], attachmentCount: 1 };
    const json = (body: unknown) => new Response(JSON.stringify(body), { status: 200, headers: { 'Content-Type': 'application/json' } });
    const fetchMock = vi.fn((url: string) => Promise.resolve(url === '/api/auth/csrf' ? json({ csrfToken: 'tok' }) : json(plan)));
    vi.stubGlobal('fetch', fetchMock);
    const out = await setPlanAttachments('c', 'p', ['id-1']);
    const [url, init] = fetchMock.mock.calls.find((c) => c[0] !== '/api/auth/csrf') as unknown as [string, RequestInit];
    expect(url).toBe('/api/lab/tutor/chats/c/plans/p/attachments');
    expect(init.method).toBe('PUT');
    expect(JSON.parse(String(init.body))).toEqual({ entryIds: ['id-1'] });
    expect(out.attachmentCount).toBe(1);
  });
});

describe('research_note event', () => {
  it('adds a note line for the step and replaces the shown line', () => {
    const a = reduceRun(initialRun, 'research_note', { stepIndex: 1, title: 'Termodinamica' });
    expect(a.lines).toEqual([{ stepIndex: 1, kind: 'note', text: 'Termodinamica' }]);
    expect(reduceRun(a, 'research_note', { stepIndex: 1, title: 'Termodinamica' }).lines).toHaveLength(1); // replay
    expect(reduceRun(a, 'research_note', { stepIndex: 'x' })).toBe(a);
  });
});

describe('error mapping', () => {
  it('maps the attachment codes in both languages', () => {
    for (const d of [itDict, en]) {
      expect(d.errors.codes.plan_not_editable).toBeTruthy();
      expect(d.errors.codes.attachments_too_large).toBeTruthy();
      expect(d.errors.codes.unsupported_attachment_kind).toBeTruthy();
    }
    const err = new ApiError({ status: 409, code: 'attachments_too_large', message: 'x' });
    expect(mapDomainErrorMessage(err, en, 'fallback')).toBe(en.errors.codes.attachments_too_large);
  });
});
