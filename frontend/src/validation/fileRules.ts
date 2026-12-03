import type { Modality } from "../api/types";
import { LIMITS, MODALITIES } from "../limits";
import { readMediaDuration } from "./mediaDuration";
import { countPdfPages } from "./pdfPages";

export type Validation = { ok: true; modality: Modality } | { ok: false; message: string };

const MB = 1024 * 1024;

export const allowedExtensions = (): string[] => MODALITIES.flatMap((m) => LIMITS[m].extensions);

export function formatMb(bytes: number): string {
  const v = bytes / MB;
  return `${Number.isInteger(v) ? v : v.toFixed(1)} MB`;
}

export function modalityForName(name: string): Modality | null {
  const lower = name.toLowerCase();
  return MODALITIES.find((m) => LIMITS[m].extensions.some((ext) => lower.endsWith(ext))) ?? null;
}

export interface ValidationContext {
  /** Files of each type already in the library or queued, to enforce the per-type count. */
  counts?: Partial<Record<Modality, number>>;
  /** Skip the per-type count (used for attached query files, which are never stored). */
  ignoreCount?: boolean;
}

/** Mirrors the server rules so a bad file is rejected before upload. The server stays authoritative. */
export async function validateFile(file: File, ctx: ValidationContext = {}): Promise<Validation> {
  const modality = modalityForName(file.name);
  if (!modality) {
    return { ok: false, message: `"${file.name}" is not a supported type. Allowed: ${allowedExtensions().join(", ")}.` };
  }
  const rule = LIMITS[modality];
  if (file.size === 0) return { ok: false, message: `"${file.name}" is empty.` };
  if (file.size > rule.maxSizeBytes) {
    return {
      ok: false,
      message: `${rule.label} files must be ${formatMb(rule.maxSizeBytes)} or smaller (this file is ${formatMb(file.size)}).`,
    };
  }
  if (!ctx.ignoreCount && (ctx.counts?.[modality] ?? 0) >= rule.maxFiles) {
    return { ok: false, message: `${rule.label} limit reached: ${rule.maxFiles} of ${rule.maxFiles} files already indexed.` };
  }
  if ((modality === "audio" || modality === "video") && rule.maxDurationSeconds !== null) {
    const result = await readMediaDuration(file, modality);
    if (!result.ok) return { ok: false, message: `"${file.name}" could not be read. It may be damaged or unsupported.` };
    if (result.seconds > rule.maxDurationSeconds + 0.001) {
      return {
        ok: false,
        message: `${rule.label} files can be at most ${rule.maxDurationSeconds} seconds long (this file is ${Math.round(result.seconds)} s).`,
      };
    }
  }
  if (modality === "pdf" && rule.maxPages !== null) {
    const result = await countPdfPages(file);
    if (!result.ok) {
      return {
        ok: false,
        message:
          result.reason === "encrypted"
            ? `"${file.name}" is password-protected. Remove the password and try again.`
            : `"${file.name}" could not be read. It may be damaged.`,
      };
    }
    if (result.pages > rule.maxPages) {
      return { ok: false, message: `PDF files can have at most ${rule.maxPages} pages (this file has ${result.pages}).` };
    }
  }
  return { ok: true, modality };
}
