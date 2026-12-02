/**
 * JobLens brand token — the single source of product naming.
 * Renaming the product means changing this file (and the Wordmark icon
 * only), never screen-level copy.
 */
export const brand = {
  name: "JobLens",
  tagline: "Job intelligence for your pipeline",
  /**
   * Local FastAPI backend — configured via Vite env when present.
   * (Contract §2: default standalone server on :8000.)
   */
  workspace: "Local workspace",
  version: "v0.1",
} as const;

export type Brand = typeof brand;
