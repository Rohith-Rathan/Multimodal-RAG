import { createContext, useCallback, useContext, useEffect, useMemo, useRef, useState, type ReactNode } from "react";
import { listFiles } from "../api/files";
import type { FileRecord, Modality } from "../api/types";

export interface LibraryState {
  groups: Partial<Record<Modality, FileRecord[]>>;
  loading: boolean;
  error: string | null;
  refresh: () => Promise<void>;
}

const LibraryContext = createContext<LibraryState | null>(null);

/** The library always comes from the API, so it survives page reloads. */
export function LibraryProvider({ children }: { children: ReactNode }) {
  const [groups, setGroups] = useState<LibraryState["groups"]>({});
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const controller = useRef<AbortController | null>(null);

  const load = useCallback(async () => {
    controller.current?.abort();
    const ctl = new AbortController();
    controller.current = ctl;
    try {
      const data = await listFiles(ctl.signal);
      setGroups(data.groups);
      setError(null);
    } catch (e) {
      if (e instanceof DOMException && e.name === "AbortError") return;
      setError(e instanceof Error ? e.message : "Could not load the library.");
    } finally {
      if (controller.current === ctl) setLoading(false);
    }
  }, []);

  const refresh = useCallback(async () => {
    setLoading(true);
    await load();
  }, [load]);

  useEffect(() => {
    // `loading` starts true; state is only set from the promise callbacks.
    const ctl = new AbortController();
    controller.current = ctl;
    listFiles(ctl.signal)
      .then((data) => {
        setGroups(data.groups);
        setError(null);
      })
      .catch((e: unknown) => {
        if (e instanceof DOMException && e.name === "AbortError") return;
        setError(e instanceof Error ? e.message : "Could not load the library.");
      })
      .finally(() => {
        if (controller.current === ctl) setLoading(false);
      });
    return () => ctl.abort();
  }, []);

  const value = useMemo(() => ({ groups, loading, error, refresh }), [groups, loading, error, refresh]);
  return <LibraryContext.Provider value={value}>{children}</LibraryContext.Provider>;
}

export function useLibrary(): LibraryState {
  const ctx = useContext(LibraryContext);
  if (!ctx) throw new Error("useLibrary must be used inside LibraryProvider");
  return ctx;
}
