export type PageResult = { ok: true; pages: number } | { ok: false; reason: "encrypted" | "unreadable" };

interface PdfDocument {
  numPages: number;
  destroy?: () => Promise<void> | void;
}
export type PdfLoader = (data: Uint8Array) => Promise<PdfDocument>;

/** pdfjs is imported only when a PDF is selected, so it stays out of the initial bundle. */
const defaultLoader: PdfLoader = async (data) => {
  const pdfjs = await import("pdfjs-dist");
  const worker = await import("pdfjs-dist/build/pdf.worker.min.mjs?url");
  pdfjs.GlobalWorkerOptions.workerSrc = worker.default;
  return pdfjs.getDocument({ data }).promise;
};

export async function countPdfPages(file: File, loader: PdfLoader = defaultLoader): Promise<PageResult> {
  try {
    const doc = await loader(new Uint8Array(await file.arrayBuffer()));
    const pages = doc.numPages;
    void doc.destroy?.();
    return { ok: true, pages };
  } catch (error) {
    const name = error instanceof Error ? error.name : "";
    return { ok: false, reason: name === "PasswordException" ? "encrypted" : "unreadable" };
  }
}
