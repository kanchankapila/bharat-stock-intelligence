import { useQuery, type QueryClient } from '@tanstack/react-query';
import type { SessionUser } from '../server/session';

export type { SessionUser };

const KEY = ['session'];

async function call(path: string, body?: unknown): Promise<SessionUser | null> {
  const res = await fetch(`/api/auth/${path}`, body === undefined ? undefined : {
    method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(body),
  });
  const data = await res.json().catch(() => null);
  if (!res.ok || !data) throw new Error(data?.error ?? 'Sign-in is not available right now.');
  return data.user;
}

/** The signed-in user. The session itself is an HttpOnly cookie that scripts cannot read; a failed check reads as signed out. */
export function useSession(): { user: SessionUser | null; loading: boolean } {
  const { data, isPending } = useQuery({ queryKey: KEY, queryFn: () => call('me'), retry: false });
  return { user: data ?? null, loading: isPending };
}

export async function signIn(queryClient: QueryClient, email: string, password: string): Promise<void> {
  queryClient.setQueryData(KEY, await call('login', { email, password }));
  // Panels refused while signed out ask again.
  void queryClient.invalidateQueries({ predicate: q => q.state.status === 'error' });
}

/** Reloads the page so nothing the signed-out account loaded stays on screen or in the cache. */
export async function signOut(): Promise<void> {
  await call('logout', {});
  window.location.reload();
}
