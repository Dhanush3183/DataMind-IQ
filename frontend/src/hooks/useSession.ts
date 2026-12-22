import { useContext } from 'react';
import { SessionContext } from '@/context/SessionContext';
import type { SessionContextValue } from '@/types/session';

export function useSession(): SessionContextValue {
  const context = useContext(SessionContext);
  if (!context) {
    throw new Error('useSession must be used within a SessionProvider.');
  }
  return context;
}
