export type Flag = "low" | "normal" | "high" | "unknown";
export type Language = "en" | "hi" | "es";
export type ReportStatus = "pending" | "processing" | "completed" | "failed";

export interface User {
  id: number;
  email: string;
  first_name: string;
  last_name: string;
  role: "member" | "admin";
  preferred_language: Language;
  email_verified: boolean;
  date_joined: string;
}

export interface Profile {
  id: number;
  display_name: string;
  relationship: "self" | "partner" | "child" | "parent" | "other";
  sex: "female" | "male" | "unspecified";
  birth_year: number | null;
  report_count: number;
  created_at: string;
}

export interface TestResult {
  id: number;
  biomarker_code: string | null;
  category: string;
  raw_name: string;
  display_name: string;
  value: string;
  unit: string;
  value_canonical: number | null;
  canonical_unit: string;
  ref_low: number | null;
  ref_high: number | null;
  ref_text: string;
  range_source: "report" | "reference_db" | "";
  flag: Flag;
  is_critical: boolean;
}

export interface ReportSummary {
  id: string;
  profile: number;
  profile_name: string;
  original_filename: string;
  content_type: string;
  status: ReportStatus;
  error: string;
  report_date: string | null;
  lab_name: string;
  extraction_method: string;
  llm_provider: string;
  processing_ms: number | null;
  result_count: number;
  abnormal_count: number;
  created_at: string;
}

export interface ReportDetail extends ReportSummary {
  results: TestResult[];
  disclaimer: string;
}

export interface Citation {
  index: number;
  title: string;
  source: string;
  url: string;
  snippet: string;
}

export interface Insights {
  language: Language;
  explanations: Record<string, { text: string; citations: Citation[]; provider: string }>;
  questions: string[];
  provider: string;
  disclaimer?: string;
}

export interface TrendPoint {
  date: string;
  value: number;
  flag: Flag;
  report_id: string;
}

export interface TrendSeries {
  code: string;
  name: string;
  category: string;
  unit: string;
  ref_low: number | null;
  ref_high: number | null;
  points: TrendPoint[];
  latest_flag: Flag;
  change_pct: number | null;
}

export interface ShareLink {
  id: number;
  label: string;
  token_prefix: string;
  expires_at: string;
  revoked_at: string | null;
  view_count: number;
  last_viewed_at: string | null;
  created_at: string;
  is_active: boolean;
  token?: string;
  path?: string;
}

export interface SharedReport {
  report: ReportDetail;
  profile: { display_name: string; sex: string; birth_year: number | null };
  insights: Insights;
  expires_at: string;
  disclaimer: string;
}

export interface Paginated<T> {
  count: number;
  next: string | null;
  previous: string | null;
  results: T[];
}
