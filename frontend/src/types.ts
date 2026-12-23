export type Lang = 'ru' | 'en';

export type OperationCategory =
  | 'encoder'
  | 'utility'
  | 'cipher_classic'
  | 'cipher_advanced'
  | 'cipher_modern'
  | 'hash'
  | 'liber_primus'
  | 'plugin';

export interface ParamOption {
  value: string;
  label: string;
}

export interface ParamSpec {
  name: string;
  label: string;
  label_ru: string;
  type: 'text' | 'textarea' | 'number' | 'select' | 'boolean';
  default: string | number | boolean;
  options?: ParamOption[] | null;
  placeholder?: string;
  min?: number | null;
  max?: number | null;
  step?: number | null;
  help_text?: string;
  help_text_ru?: string;
}

export interface OperationSpec {
  id: string;
  name: string;
  name_ru: string;
  category: OperationCategory;
  description: string;
  description_ru: string;
  params: ParamSpec[];
  reversible: boolean;
  tags: string[];
  source: string;
}

export interface RecipeStep {
  uid: string;
  op_id: string;
  params: Record<string, string | number | boolean>;
  enabled: boolean;
  breakpoint: boolean;
}

export interface PipelineStepTrace {
  index: number;
  op_id: string;
  name: string;
  status: 'ok' | 'skipped' | 'error';
  elapsed_ms: number;
  byte_length: number;
  preview: string;
  hex_preview: string;
  is_binary: boolean;
  meta: Record<string, unknown>;
  error: string | null;
}

export interface PipelineOutput {
  text: string;
  hex: string;
  base64: string;
  is_binary: boolean;
  byte_length: number;
  truncated: boolean;
}

export interface PipelineErrorItem {
  index: number;
  op_id: string;
  message: string;
  code: string;
}

export interface PipelineResult {
  output: PipelineOutput;
  steps: PipelineStepTrace[];
  errors: PipelineErrorItem[];
  stopped_at_breakpoint: number | null;
  elapsed_ms: number;
}

export interface DetectionItem {
  kind: string;
  label: string;
  label_ru: string;
  confidence: number;
  reason: string;
  reason_ru: string;
  suggested_operation: { op_id: string; params: Record<string, string | number | boolean> } | null;
}

export interface FreqPoint {
  char: string;
  count: number;
  observed_pct: number;
  expected_pct: number;
}

export interface AnalysisStats {
  language: string;
  byte_length: number;
  char_length: number;
  en_letters: number;
  ru_letters: number;
  entropy_bytes: number;
  entropy_chars: number;
  ic_en: number;
  ic_ru: number;
  chi_sq_en: number | null;
  chi_sq_ru: number | null;
  expected_ic: number;
  freq_profile: FreqPoint[];
  top_chars: { char: string; count: number; pct: number }[];
  bigrams: { gram: string; count: number; pct: number }[];
  trigrams: { gram: string; count: number; pct: number }[];
  kasiski: {
    repeats: { sequence: string; count: number; distances: number[] }[];
    factor_counts: { factor: number; count: number }[];
    ic_by_period?: { length: number; avg_ic: number }[];
    key_length_candidates: { length: number; avg_ic: number; kasiski_hits: number; score: number }[];
  };
}

export interface AnalyzeResult {
  detections: DetectionItem[];
  stats: AnalysisStats;
}

export interface MagicCandidate {
  score: number;
  confidence: number;
  language: string;
  description: string;
  description_ru: string;
  output_preview: string;
  recipe: { op_id: string; params: Record<string, string | number | boolean> }[];
}

export interface MagicResult {
  results: MagicCandidate[];
  elapsed_ms: number;
  timed_out: boolean;
  total_candidates: number;
}

export interface FileInspectResult {
  filename: string;
  size_bytes: number;
  file_type: string;
  mime_type: string;
  hashes: { md5: string; sha1: string; sha256: string };
  entropy: number;
  entropy_profile: { offset: number; size: number; entropy: number }[];
  metadata: Record<string, string>;
  embedded_signatures: { offset: number; offset_hex: string; signature: string; magic_hex: string }[];
  strings: { offset: number; offset_hex: string; value: string }[];
  hex_dump: string;
  hex_truncated: boolean;
}

export interface StegoResult {
  filename: string;
  file_type: string;
  lsb: {
    kind: string;
    byte_length: number;
    printable_ratio: number;
    ascii_head: string;
    text_preview: string;
    hex_preview: string;
    width?: number;
    height?: number;
    mode?: string;
    channels?: string;
    bit_plane?: number;
  };
  bit_planes: { plane: number; channel: string; data_url: string }[];
}

export interface ExperimentRecord {
  id: number;
  title: string;
  input_text: string;
  input_base64: string;
  recipe: { op_id: string; params: Record<string, string | number | boolean>; enabled?: boolean; breakpoint?: boolean }[];
  output_preview: string;
  notes: string;
  tags: string;
  created_at: string;
}

export interface SavedRecipeRecord {
  id: number;
  name: string;
  description: string;
  recipe: { op_id: string; params: Record<string, string | number | boolean>; enabled?: boolean; breakpoint?: boolean }[];
  created_at: string;
}
