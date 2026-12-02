/**
 * Job object — mirrors Docs/api/api-contract.md §4 exactly.
 * Every field is present; `null` means unknown / not yet analyzed.
 * Frontend must treat all nullable fields as possibly-null.
 */

export const CATEGORIES = [
  "AI/ML",
  "Backend",
  "Frontend",
  "Full Stack",
  "Data",
  "DevOps/Cloud",
  "Mobile",
  "QA/Testing",
  "Cybersecurity",
  "Software Development",
  "Other",
] as const;

export const SENIORITIES = [
  "Intern",
  "Fresher",
  "Junior",
  "Mid",
  "Senior",
  "Lead",
  "Other",
] as const;

export const EMPLOYMENT_TYPES = [
  "Full Time",
  "Part Time",
  "Internship",
  "Contract",
  "Freelance",
  "Temporary",
  "Other",
] as const;

export const WORK_MODES = ["Remote", "Hybrid", "Onsite", "Other"] as const;

export const REQUIREMENTS = ["required", "preferred", "flexible"] as const;

/**
 * Case-sensitive lowercase enum (contract §5: `analysis_status` must be
 * sent exactly in this case).
 */
export const ANALYSIS_STATUSES = ["pending", "processing", "completed", "failed", "no_jd"] as const;

export type Category = (typeof CATEGORIES)[number];
export type Seniority = (typeof SENIORITIES)[number];
export type EmploymentType = (typeof EMPLOYMENT_TYPES)[number];
export type WorkMode = (typeof WORK_MODES)[number];
export type Requirement = (typeof REQUIREMENTS)[number];
export type AnalysisStatus = (typeof ANALYSIS_STATUSES)[number];

export interface Job {
  id: number;
  title: string | null;
  company: string | null;
  location: string | null;
  experience: string | null;
  salary: string | null;
  /** Raw JD — may contain HTML. Must be sanitized before rendering. */
  description: string | null;
  url: string;
  source: string;
  external_job_id: string | null;
  posted_at: string | null;
  discovered_at: string | null;
  is_applied: boolean;
  is_walkin: boolean;
  is_not_interested: boolean;

  /** Who submitted the application: "user" | "agent" (null = unknown). */
  application_source: "user" | "agent" | null;
  applied_at: string | null;

  /** Set when an agent submitted JD content via MCP update_job_jd. */
  jd_fetched_at: string | null;
  jd_page_url: string | null;

  analysis_status: AnalysisStatus;
  analysis_version: number | null;
  analysis_error: string | null;

  category: Category | null;
  role: string | null;
  seniority: Seniority | null;
  employment_type: EmploymentType | null;
  work_mode: WorkMode | null;

  city: string | null;
  state: string | null;
  country: string | null;

  education_level: string | null;
  degree: string | null;
  education_field: string | null;
  education_requirement: Requirement | null;

  experience_min_years: number | null;
  experience_max_years: number | null;
  experience_requirement: Requirement | null;

  jd_fetch_status: "fetched" | "partial" | "completed" | null;
  jd_fetch_error: string | null;

  /** Canonical skill names — empty until analyzed. */
  skills: string[];
  /** Controlled tag names — empty until analyzed. */
  tags: string[];
}

/** Create jobs is an admin/internal op (§7) — not surfaced in normal UI. */
export interface JobCreatePayload {
  url?: string;
  source?: string;
  title?: string;
  company?: string;
  location?: string;
  experience?: string;
  salary?: string;
  description?: string;
  external_job_id?: string;
  posted_at?: string | null;
  is_applied?: boolean;
  is_walkin?: boolean;
  is_not_interested?: boolean;
  application_source?: "user" | "agent" | null;
}

/** PATCH /jobs/{id} supported fields (§7). */
export interface JobUpdatePayload {
  title?: string | null;
  company?: string | null;
  location?: string | null;
  experience?: string | null;
  salary?: string | null;
  description?: string | null;
  url?: string | null;
  source?: string | null;
  external_job_id?: string | null;
  posted_at?: string | null;
  is_applied?: boolean;
  is_walkin?: boolean;
  is_not_interested?: boolean;
  application_source?: "user" | "agent" | null;
}

export interface JobCreateResponse {
  created: boolean;
  job: Job;
}

export interface JobDeleteResponse {
  deleted: boolean;
  job_id: number;
}

export interface AnalysisResetResponse {
  reset: boolean;
  job_id: number;
  analysis_status: AnalysisStatus;
}
