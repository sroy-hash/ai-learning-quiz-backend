import { useCallback, useEffect, useRef, useState } from 'react';
import { errorText } from '@/services/apiClient';

/** Read one thing from the API: loading, the error text, and a way to try again. `key` changes start over. */
export function useLoad<T>(key: string, load: () => Promise<T>) {
  const [state, setState] = useState<{ key: string; data: T | null; error: string | null }>({
    key, data: null, error: null,
  });
  const loadRef = useRef(load);
  loadRef.current = load;
  const runNo = useRef(0);

  const reload = useCallback(async () => {
    const mine = ++runNo.current;
    try {
      const data = await loadRef.current();
      if (mine === runNo.current) setState({ key, data, error: null });
    } catch (err) {
      if (mine === runNo.current) setState((old) => ({ key, data: old.key === key ? old.data : null, error: errorText(err) }));
    }
  }, [key]);

  useEffect(() => {
    void reload();
    return () => {
      runNo.current += 1;
    };
  }, [reload]);

  const current = state.key === key ? state : { data: null, error: null };
  const setData = useCallback((data: T) => {
    runNo.current += 1; // an older answer still on its way must not overwrite this
    setState({ key, data, error: null });
  }, [key]);
  return { data: current.data, error: current.error, reload, setData };
}
