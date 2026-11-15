import { z } from 'zod';
import { suiteRequest } from '@/lib/suite-http';
import {
  type GroupCreate,
  type GroupDetailRead,
  groupDetailReadSchema,
  type GroupList,
  groupListSchema,
  type GroupMemberAdd,
  type GroupUpdate,
} from './schemas';

export async function listGroups(limit = 50, offset = 0): Promise<GroupList> {
  return suiteRequest(
    `/api/suite/groups?limit=${limit}&offset=${offset}`,
    groupListSchema,
    {
      method: 'GET',
      headers: { Accept: 'application/json' },
    },
  );
}

export async function getGroup(groupId: string): Promise<GroupDetailRead> {
  return suiteRequest(`/api/suite/groups/${groupId}`, groupDetailReadSchema, {
    method: 'GET',
    headers: { Accept: 'application/json' },
  });
}

export async function createGroup(payload: GroupCreate): Promise<GroupDetailRead> {
  return suiteRequest('/api/suite/groups', groupDetailReadSchema, {
    method: 'POST',
    headers: {
      'Content-Type': 'application/json',
      Accept: 'application/json',
    },
    body: JSON.stringify(payload),
  });
}

export async function updateGroup(
  groupId: string,
  payload: GroupUpdate,
): Promise<GroupDetailRead> {
  return suiteRequest(`/api/suite/groups/${groupId}`, groupDetailReadSchema, {
    method: 'PATCH',
    headers: {
      'Content-Type': 'application/json',
      Accept: 'application/json',
    },
    body: JSON.stringify(payload),
  });
}

export async function deleteGroup(groupId: string): Promise<void> {
  await suiteRequest(`/api/suite/groups/${groupId}`, z.undefined(), {
    method: 'DELETE',
  });
}

export async function addGroupMember(
  groupId: string,
  payload: GroupMemberAdd,
): Promise<GroupDetailRead> {
  return suiteRequest(`/api/suite/groups/${groupId}/members`, groupDetailReadSchema, {
    method: 'POST',
    headers: {
      'Content-Type': 'application/json',
      Accept: 'application/json',
    },
    body: JSON.stringify(payload),
  });
}

export async function removeGroupMember(
  groupId: string,
  userId: string,
): Promise<void> {
  await suiteRequest(`/api/suite/groups/${groupId}/members/${userId}`, z.undefined(), {
    method: 'DELETE',
  });
}
