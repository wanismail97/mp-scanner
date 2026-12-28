/**
 * Typed client for the MP Scanner API (`/api/v1`), shared by the web and Android apps.
 * Every call returns the response data or throws an `ApiError` in the API's error format.
 */
import type { ErrorDetail, paths } from "@mp-scanner/shared-types";
import createClient, { type Client, type ClientOptions } from "openapi-fetch";

export class ApiError extends Error {
  readonly status: number;
  readonly code: string;
  readonly details: unknown;
  readonly requestId: string | null;

  constructor(status: number, body: Partial<ErrorDetail> | undefined, fallback: string) {
    super(body?.message ?? fallback);
    this.name = "ApiError";
    this.status = status;
    this.code = body?.code ?? "http_error";
    this.details = body?.details ?? null;
    this.requestId = body?.request_id ?? null;
  }

  get isUnauthorized(): boolean {
    return this.status === 401;
  }
}

export type ApiClient = Client<paths>;

/** `credentials: "include"` sends the HttpOnly session cookie set by `/auth/login`. */
export function createApiClient(options: ClientOptions = {}): ApiClient {
  return createClient<paths>({ baseUrl: "", credentials: "include", ...options });
}

interface FetchResult<T> {
  data?: T;
  error?: unknown;
  response: Response;
}

/** Return `data` or throw `ApiError`. Use with any `client.GET/POST/PATCH/DELETE` call. */
export async function unwrap<T>(call: Promise<FetchResult<T>>): Promise<T> {
  const { data, error, response } = await call;
  if (!response.ok || error !== undefined) {
    const body = (error as { error?: Partial<ErrorDetail> } | undefined)?.error;
    throw new ApiError(response.status, body, `${response.status} ${response.statusText}`);
  }
  return data as T;
}

/** Validation errors from the API carry field locations; map them to `field -> message`. */
export function fieldErrors(err: unknown): Record<string, string> {
  if (!(err instanceof ApiError) || !Array.isArray(err.details)) return {};
  const out: Record<string, string> = {};
  for (const d of err.details as { loc?: unknown[]; msg?: string }[]) {
    const loc = (d.loc ?? []).filter((p) => p !== "body");
    const key = loc.length ? loc.join(".") : "_";
    out[key] ??= (d.msg ?? "Invalid value").replace(/^Value error, /, "");
  }
  return out;
}
