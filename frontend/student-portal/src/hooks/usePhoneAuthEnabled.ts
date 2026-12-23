import { useQuery } from '@tanstack/react-query';
import { getPhoneAuthConfig } from '@/api/client';

/** Whether phone login is on. If the check fails, email login still works. */
export function usePhoneAuthEnabled() {
  const { data, isPending } = useQuery({
    queryKey: ['phoneAuthConfig'],
    queryFn: getPhoneAuthConfig,
    staleTime: Infinity,
    retry: 1,
  });
  return { enabled: data?.enabled === true, isPending };
}
