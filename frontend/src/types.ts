export type DocumentMeta = {
  id: string;
  filename: string;
  content_type: string;
  extension: string;
  size_bytes: number;
  sha256: string;
  page_count: number;
  word_count: number;
  char_count: number;
  language: string;
  status: string;
  created_at: string;
  preview?: string;
  table_count?: number;
};

export type Capabilities = {
  llm_enabled: boolean;
  model: string | null;
  max_upload_mb: number;
  supported_formats: string[];
  operations: string[];
  engines: string[];
};

export type OperationResponse = {
  document_id?: string;
  operation: string;
  engine: string;
  model: string;
  latency_ms?: number;
  question?: string;
  result: Record<string, unknown>;
};

export type View = "workspace" | "compare";
