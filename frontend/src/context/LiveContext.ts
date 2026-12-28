import { createContext, useContext } from 'react';
import type { ApiUser } from '@/services/apiClient';

/** Extra things only the live pages need. */
export interface LiveContextValue {
  user: ApiUser | null;
  /** Read the lists again after a change. Resolves when the pages show the new data. */
  reload: () => Promise<void>;
  setUser: (user: ApiUser) => void;
}

export const LiveContext = createContext<LiveContextValue | null>(null);

export function useLive(): LiveContextValue {
  const ctx = useContext(LiveContext);
  if (!ctx) throw new Error('useLive must be used inside LiveProviders');
  return ctx;
}
