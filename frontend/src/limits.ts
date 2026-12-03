import type { Modality } from "./api/types";

const MB = 1024 * 1024;

export interface ModalityRule {
  maxFiles: number;
  maxSizeBytes: number;
  maxDurationSeconds: number | null;
  maxPages: number | null;
  extensions: string[];
  label: string;
}

/** Mirrors backend/app/limits.py. A parity test fails if the two drift. */
export const LIMITS: Record<Modality, ModalityRule> = {
  text: { maxFiles: 20, maxSizeBytes: 1 * MB, maxDurationSeconds: null, maxPages: null, extensions: [".txt"], label: "Text" },
  pdf: { maxFiles: 20, maxSizeBytes: 10 * MB, maxDurationSeconds: null, maxPages: 50, extensions: [".pdf"], label: "PDF" },
  image: {
    maxFiles: 20,
    maxSizeBytes: 5 * MB,
    maxDurationSeconds: null,
    maxPages: null,
    extensions: [".png", ".jpg", ".jpeg", ".webp"],
    label: "Image",
  },
  audio: { maxFiles: 20, maxSizeBytes: 10 * MB, maxDurationSeconds: 60, maxPages: null, extensions: [".mp3", ".wav"], label: "Audio" },
  video: { maxFiles: 20, maxSizeBytes: 20 * MB, maxDurationSeconds: 30, maxPages: null, extensions: [".mp4"], label: "Video" },
};

export const MODALITIES = Object.keys(LIMITS) as Modality[];
