// These types mirror src/rag_platform/api/schemas.py in the Python backend.
export type RetrievalMode = "dense" | "keyword" | "hybrid";
export type Visibility = "private" | "tenant";

export interface ErrorResponse {
  error_code: string;
  message: string;
  request_id: string;
  details: Record<string, unknown>;
}

export interface LoginRequest {
  email: string;
  password: string;
}

export interface RegisterRequest extends LoginRequest {
  tenant_name: string;
}

export interface TokenResponse {
  access_token: string;
  token_type: "bearer";
  user_id: string;
  tenant_id: string;
  role: string;
}

export interface User {
  id: string;
  tenant_id: string;
  email: string;
  role: string;
}

export interface DocumentItem {
  id: string;
  filename: string;
  mime_type: string;
  size_bytes: number;
  visibility: Visibility;
  status: "pending" | "processing" | "indexed" | "failed";
  page_count: number;
  chunk_count: number;
  deduplicated: boolean;
  latest_job_id: string | null;
  created_at: string;
}

export interface DocumentListResponse {
  items: DocumentItem[];
  total: number;
  limit: number;
  offset: number;
}

export interface IngestionJob {
  id: string;
  document_id: string;
  status: "queued" | "running" | "completed" | "failed";
  retries: number;
  error_message: string | null;
  duration_ms: number | null;
  started_at: string | null;
  finished_at: string | null;
  created_at: string;
}

export interface QueryRequest {
  question: string;
  retrieval_mode: RetrievalMode;
  top_k: number;
  similarity_threshold?: number | null;
  use_reranker?: boolean;
  document_ids?: string[] | null;
  filename?: string | null;
}

export interface Citation {
  chunk_id: string;
  document_id: string;
  page: number;
}

export interface Passage {
  chunk_id: string;
  document_id: string;
  filename: string;
  page_number: number;
  score: number;
  retrieval_source: string;
  excerpt: string;
}

export interface QueryResponse {
  request_id: string;
  answer: string;
  citations: Citation[];
  abstained: boolean;
  reason: string | null;
  dropped_citation_ids: string[];
  passages: Passage[];
  model: string;
  prompt_tokens: number;
  completion_tokens: number;
  estimated_cost_usd: number;
  latency_ms: number;
}
