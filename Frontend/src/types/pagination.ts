import type { Job } from "./job";

/** GET /jobs response — pagination envelope (§5); no has_next — derive it. */
export interface JobListResponse {
  items: Job[];
  total: number;
  page: number;
  page_size: number;
  pages: number;
}

export const deriveHasNext = (r: Pick<JobListResponse, "page" | "pages">) =>
  r.page < r.pages;

export const deriveHasPrev = (r: Pick<JobListResponse, "page">) => r.page > 1;
