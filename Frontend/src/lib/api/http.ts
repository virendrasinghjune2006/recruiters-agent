import { API_BASE_URL } from "../../config/api";
import { getAccessToken, refreshSession } from "../auth/authClient";

/**
 * Normalized application error — every API failure funnels through this so
 * screens can render ErrorState# consistently (contract §4: errors are
 * FastAPI `{"detail": string | array}`).
 */
export interface AppError {
  kind: "http" | "network";
  status?: number;
  message: string;
  detail?: unknown;
}

export class ApiError extends Error implements AppError {
  kind: AppError["kind"];
  status?: number;
  detail?: unknown;

  constructor(init: AppError) {
    super(init.message);
    this.name = "ApiError";
    this.kind = init.kind;
    this.status = init.status;
    this.detail = init.detail;
  }
}

function extractDetail(detail: unknown): string {
  if (typeof detail === "string") return detail;
  if (Array.isArray(detail)) {
    // FastAPI validation errors: [{loc, msg, type}, …]
    const msgs = detail
      .map((d) =>
        typeof d === "object" && d !== null && "msg" in d
          ? String((d as Record<string, unknown>).msg)
          : String(d),
      )
      .join("; ");
    return msgs || "Validation failed";
  }
  if (detail) return JSON.stringify(detail);
  return "Request failed";
}

export async function apiFetch<T>(
  path: string,
  init?: { method?: string; body?: unknown },
): Promise<T> {
  const notAuthPath = !path.startsWith("/api/auth");

  const rawBody = init?.body as BodyInit | undefined;

  const isFormDataBody = typeof FormData !== "undefined" && rawBody instanceof FormData;

  const body: BodyInit | undefined =
    rawBody === undefined || rawBody === null
      ? undefined
      : isFormDataBody
        ? (rawBody as FormData)
        : JSON.stringify(rawBody);

  const send = (): Promise<Response> =>
    fetch(`${API_BASE_URL}${path}`, {
      method: init?.method ?? "GET",
      headers: {
        ...(body !== undefined && !isFormDataBody
          ? { "Content-Type": "application/json" }
          : {}),
        // Attach the in-memory access JWT when the session is awake.
        ...(getAccessToken()
          ? { Authorization: `Bearer ${getAccessToken() as string}` }
          : {}),
      },
      body,
      // Refresh/logout ride on the HttpOnly cookie.
      credentials: "include",
    });

  let response: Response;
  try {
    response = await send();
  } catch {
    // fetch rejection = network-level failure (backend down, CORS hard-block,
    // timeout). The UI must render a calm "Can't reach the backend" state.
    throw new ApiError({
      kind: "network",
      message: "Can't reach the backend",
      detail: `FastAPI at ${API_BASE_URL} is unreachable.`,
    });
  }

  // 401 with an expired access JWT → shared silent refresh → retry ONCE.
  // refreshSession() deduplicates concurrent callers because the backend
  // rotates refresh tokens and rejects reuse of an already-rotated token.
  if (response.status === 401 && notAuthPath) {
    const refreshed = await refreshSession();
    if (refreshed) {
      try {
        response = await send();
      } catch {
        throw new ApiError({
          kind: "network",
          message: "Can't reach the backend",
          detail: `FastAPI at ${API_BASE_URL} is unreachable.`,
        });
      }
    }
  }

  if (response.ok) {
    try {
      return (await response.json()) as T;
    } catch {
      // e.g. delete/empty bodies
      return {} as T;
    }
  }

  let message = response.statusText || "Unexpected error";
  let detailNext: unknown = undefined;
  try {
    const body = (await response.json()) as { detail?: unknown };
    if (body.detail !== undefined) {
      message = extractDetail(body.detail);
      detailNext = body.detail;
    }
  } catch {
    /* non-JSON error body */
  }

  throw new ApiError({
    kind: "http",
    status: response.status,
    message,
    detail: detailNext,
  });
}

/** URLSearchParams with skip-if-empty semantics for optional filters. */
export function buildQuery(params: Record<string, string | number | boolean | undefined | null>): string {
  const search = new URLSearchParams();
  for (const [key, value] of Object.entries(params)) {
    if (value === undefined || value === null || value === "") continue;
    search.append(key, String(value));
  }
  const s = search.toString();
  return s ? `?${s}` : "";
}
