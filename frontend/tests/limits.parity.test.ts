import { expect, test } from "vitest";
import backend from "./fixtures/limits.json";
import { LIMITS, MODALITIES } from "../src/limits";

test("frontend limits match the backend limits table", () => {
  expect(Object.keys(backend).sort()).toEqual([...MODALITIES].sort());
  for (const m of MODALITIES) {
    const b = backend[m as keyof typeof backend];
    const f = LIMITS[m];
    expect(f.maxFiles).toBe(b.max_files);
    expect(f.maxSizeBytes).toBe(b.max_size_bytes);
    expect(f.maxDurationSeconds).toBe(b.max_duration_seconds);
    expect(f.maxPages).toBe(b.max_pages);
    expect(f.extensions).toEqual(b.extensions);
  }
});
