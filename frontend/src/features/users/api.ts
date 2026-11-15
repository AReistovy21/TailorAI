import { type UserRead, userReadSchema } from '@/features/auth/schemas';
import { suiteRequest } from '@/lib/suite-http';
import {
  type UserCreate,
  type UserList,
  userListSchema,
  type UserUpdate,
} from './schemas';

export async function listUsers(limit = 50, offset = 0): Promise<UserList> {
  return suiteRequest(
    `/api/suite/users?limit=${limit}&offset=${offset}`,
    userListSchema,
    {
      method: 'GET',
      headers: { Accept: 'application/json' },
    },
  );
}

export async function createUser(payload: UserCreate): Promise<UserRead> {
  return suiteRequest('/api/suite/users', userReadSchema, {
    method: 'POST',
    headers: {
      'Content-Type': 'application/json',
      Accept: 'application/json',
    },
    body: JSON.stringify(payload),
  });
}

export async function updateUser(
  userId: string,
  payload: UserUpdate,
): Promise<UserRead> {
  return suiteRequest(`/api/suite/users/${userId}`, userReadSchema, {
    method: 'PATCH',
    headers: {
      'Content-Type': 'application/json',
      Accept: 'application/json',
    },
    body: JSON.stringify(payload),
  });
}
