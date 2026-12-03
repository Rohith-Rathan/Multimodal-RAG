// Types mirror specs/001-multimodal-rag-app/contracts/openapi.yaml

export type Modality = "text" | "pdf" | "image" | "audio" | "video";
export type FileStatus = "processing" | "ready" | "failed";

export interface FileRecord {
  file_id: string;
  filename: string;
  modality: Modality;
  mime_type: string;
  size_bytes: number;
  s3_url: string;
  status: FileStatus;
  error_code?: string | null;
  chunk_count: number;
  duration_seconds?: number | null;
  page_count?: number | null;
  uploaded_at: string;
  expires_at: string;
}

export interface ModalityLimitsView {
  max_files: number;
  max_size_bytes: number;
  max_duration_seconds: number | null;
  max_pages: number | null;
  extensions: string[];
}

export interface LibraryResponse {
  groups: Partial<Record<Modality, FileRecord[]>>;
  limits: Record<Modality, ModalityLimitsView>;
}

export interface SearchResult {
  file_id: string;
  filename: string;
  modality: Modality;
  score: number;
  preview_url: string;
  excerpt?: string | null;
  chunk_index?: number | null;
}

export interface SearchResponse {
  results: SearchResult[];
  notice?: string | null;
}

export interface AnswerSource {
  file_id: string;
  filename: string;
  chunk_index?: number | null;
}

export interface ChatResponse {
  answer?: string | null;
  answer_sources?: AnswerSource[];
  answer_error?: string | null;
  text_results: SearchResult[];
  media_results: SearchResult[];
  unverified_citations?: string[];
  notice?: string | null;
}

export interface ErrorBody {
  code: string;
  message: string;
  details?: Record<string, unknown>;
}
