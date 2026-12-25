import React, { useEffect, useRef, useState } from 'react';
import { useQueryClient } from '@tanstack/react-query';
import { signIn } from '../lib/session';

/** There is no sign-up here: accounts are made on the server's own machine with `npm run auth:user`. */
export function SignInDialog({ onClose }: { onClose: () => void }) {
  const ref = useRef<HTMLDialogElement>(null);
  const queryClient = useQueryClient();
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  useEffect(() => { ref.current?.showModal(); }, []);

  const submit = async (e: React.FormEvent<HTMLFormElement>) => {
    e.preventDefault();
    const form = new FormData(e.currentTarget);
    setBusy(true);
    setError(null);
    try {
      await signIn(queryClient, String(form.get('email')), String(form.get('password')));
      onClose();
    } catch (err) {
      setError((err as Error).message);
      setBusy(false);
    }
  };

  return (
    <dialog ref={ref} onClose={onClose} aria-labelledby="sign-in-title" className="v1-card m-auto w-[min(24rem,calc(100vw-2rem))] p-6 text-ink backdrop:bg-black/40">
      <form onSubmit={submit} className="space-y-4">
        <h2 id="sign-in-title" className="text-lg font-bold">Sign in</h2>
        <label className="block text-sm font-medium">Email
          <input name="email" type="email" autoComplete="username" required autoFocus className="v1-input mt-1 h-10" />
        </label>
        <label className="block text-sm font-medium">Password
          <input name="password" type="password" autoComplete="current-password" required className="v1-input mt-1 h-10" />
        </label>
        {error && <p role="alert" className="text-sm v1-text-bearish">{error}</p>}
        <div className="flex justify-end gap-2">
          <button type="button" onClick={() => ref.current?.close()} className="v1-btn-secondary">Cancel</button>
          <button type="submit" disabled={busy} className="v1-btn-primary">{busy ? 'Signing in…' : 'Sign in'}</button>
        </div>
      </form>
    </dialog>
  );
}
