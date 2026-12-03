export type DurationResult = { ok: true; seconds: number } | { ok: false };

const TIMEOUT_MS = 10_000;

/** Reads audio/video duration from the browser's media metadata (object URL is always revoked). */
export function readMediaDuration(file: File, kind: "audio" | "video"): Promise<DurationResult> {
  return new Promise((resolve) => {
    const element = document.createElement(kind);
    const url = URL.createObjectURL(file);
    let settled = false;
    const finish = (result: DurationResult) => {
      if (settled) return;
      settled = true;
      clearTimeout(timer);
      element.removeAttribute("src");
      URL.revokeObjectURL(url);
      resolve(result);
    };
    const timer = setTimeout(() => finish({ ok: false }), TIMEOUT_MS);
    element.preload = "metadata";
    element.onloadedmetadata = () =>
      finish(Number.isFinite(element.duration) && element.duration > 0 ? { ok: true, seconds: element.duration } : { ok: false });
    element.onerror = () => finish({ ok: false });
    element.src = url;
  });
}
