import { useCallback, useEffect, useReducer, useRef } from "react";
import { uploadFile } from "../api/files";
import type { Modality } from "../api/types";
import { modalityForName, validateFile } from "../validation/fileRules";

export type UploadStatus = "validating" | "queued" | "uploading" | "processing" | "ready" | "failed";

export interface UploadItem {
  id: number;
  file: File;
  status: UploadStatus;
  error?: string;
}

export const MAX_PARALLEL = 2;
/** fetch cannot report upload completion, so an upload still pending after this is shown as "processing". */
export const PROCESSING_AFTER_MS = 1500;

type Action =
  | { type: "add"; items: UploadItem[] }
  | { type: "set"; id: number; patch: Partial<UploadItem> }
  | { type: "clear" };

function reducer(state: UploadItem[], action: Action): UploadItem[] {
  switch (action.type) {
    case "add":
      return [...state, ...action.items];
    case "set":
      return state.map((i) => (i.id === action.id ? { ...i, ...action.patch } : i));
    case "clear":
      return state.filter((i) => i.status !== "ready" && i.status !== "failed");
  }
}

export function useUploadQueue(
  libraryCounts: Partial<Record<Modality, number>>,
  onUploaded: () => void | Promise<void>,
) {
  const [items, dispatch] = useReducer(reducer, []);
  const nextId = useRef(1);
  const started = useRef(new Set<number>());
  const countsRef = useRef(libraryCounts);
  const onUploadedRef = useRef(onUploaded);
  const itemsRef = useRef(items);
  useEffect(() => {
    countsRef.current = libraryCounts;
    onUploadedRef.current = onUploaded;
    itemsRef.current = items;
  });

  const validateAndQueue = useCallback(async (id: number, file: File) => {
    const queuedPerType: Partial<Record<Modality, number>> = { ...countsRef.current };
    for (const i of itemsRef.current) {
      if (i.id !== id && (i.status === "queued" || i.status === "uploading" || i.status === "processing")) {
        // queued files of the same type count toward the cap
        const m = modalityForName(i.file.name);
        if (m) queuedPerType[m] = (queuedPerType[m] ?? 0) + 1;
      }
    }
    const result = await validateFile(file, { counts: queuedPerType });
    dispatch({ type: "set", id, patch: result.ok ? { status: "queued" } : { status: "failed", error: result.message } });
  }, []);

  const add = useCallback(
    (files: File[]) => {
      const created = files.map((file) => ({ id: nextId.current++, file, status: "validating" as const }));
      dispatch({ type: "add", items: created });
      for (const item of created) void validateAndQueue(item.id, item.file);
    },
    [validateAndQueue],
  );

  const retry = useCallback(
    (id: number) => {
      const item = itemsRef.current.find((i) => i.id === id);
      if (!item) return;
      started.current.delete(id);
      dispatch({ type: "set", id, patch: { status: "validating", error: undefined } });
      void validateAndQueue(id, item.file);
    },
    [validateAndQueue],
  );

  // Pump: start queued uploads while fewer than MAX_PARALLEL are active.
  useEffect(() => {
    const active = items.filter((i) => i.status === "uploading" || i.status === "processing").length;
    const toStart = items.filter((i) => i.status === "queued" && !started.current.has(i.id)).slice(0, MAX_PARALLEL - active);
    for (const item of toStart) {
      started.current.add(item.id);
      dispatch({ type: "set", id: item.id, patch: { status: "uploading" } });
      const timer = setTimeout(() => dispatch({ type: "set", id: item.id, patch: { status: "processing" } }), PROCESSING_AFTER_MS);
      uploadFile(item.file)
        .then(async () => {
          clearTimeout(timer);
          dispatch({ type: "set", id: item.id, patch: { status: "ready" } });
          await onUploadedRef.current();
        })
        .catch((e: unknown) => {
          clearTimeout(timer);
          dispatch({
            type: "set",
            id: item.id,
            patch: { status: "failed", error: e instanceof Error ? e.message : "Upload failed." },
          });
        });
    }
  }, [items]);

  const clearFinished = useCallback(() => dispatch({ type: "clear" }), []);
  return { items, add, retry, clearFinished };
}
