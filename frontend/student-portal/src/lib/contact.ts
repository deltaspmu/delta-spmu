import type { User } from '@/types';

/** The contact to show for a user. Phone-only accounts have no real email. */
export const displayContact = (user: User): string =>
  (user.phone_only && user.verified_phone) || user.email;
