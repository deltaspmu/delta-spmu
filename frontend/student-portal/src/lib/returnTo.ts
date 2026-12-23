import type { Location } from 'react-router-dom';

/**
 * Where to send someone after they log in or sign up.
 *
 * Pages that send a visitor to /login or /register pass `{ from: location }` as
 * router state; both auth pages hand it on to each other.
 */
export function getReturnPath(state: unknown): string {
  const from = (state as { from?: Partial<Location> } | null)?.from;
  return from?.pathname ? `${from.pathname}${from.search ?? ''}` : '/dashboard';
}
