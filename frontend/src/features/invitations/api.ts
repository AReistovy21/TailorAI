import { suiteRequest } from '@/lib/suite-http';
import {
  type InvitationCreate,
  type InvitationCreated,
  invitationCreatedSchema,
  invitationListSchema,
  type InvitationRead,
  invitationReadSchema,
  type InvitationVerify,
  invitationVerifySchema,
  invitationAcceptedSchema,
} from './schemas';

export async function listInvitations(): Promise<{
  items: InvitationRead[];
  total: number;
}> {
  return suiteRequest('/api/suite/invitations', invitationListSchema, {
    method: 'GET',
    headers: { Accept: 'application/json' },
  });
}

export async function inviteUser(payload: InvitationCreate): Promise<InvitationCreated> {
  return suiteRequest('/api/suite/users/invite', invitationCreatedSchema, {
    method: 'POST',
    headers: {
      'Content-Type': 'application/json',
      Accept: 'application/json',
    },
    body: JSON.stringify(payload),
  });
}

export async function revokeInvitation(invitationId: string): Promise<InvitationRead> {
  return suiteRequest(
    `/api/suite/invitations/${invitationId}/revoke`,
    invitationReadSchema,
    {
      method: 'POST',
      headers: { Accept: 'application/json' },
    },
  );
}

export async function verifyInvitation(token: string): Promise<InvitationVerify> {
  return suiteRequest(
    `/api/suite/invitations/verify?token=${encodeURIComponent(token)}`,
    invitationVerifySchema,
    {
      method: 'GET',
      headers: { Accept: 'application/json' },
    },
  );
}

export async function acceptInvitation(
  token: string,
  password: string,
): Promise<{ email: string }> {
  return suiteRequest('/api/suite/invitations/accept', invitationAcceptedSchema, {
    method: 'POST',
    headers: {
      'Content-Type': 'application/json',
      Accept: 'application/json',
    },
    body: JSON.stringify({ token, password }),
  });
}
