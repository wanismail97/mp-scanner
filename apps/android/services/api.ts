/**
 * API access for the Android app. The same typed client as the web, authenticated with the
 * Bearer token returned by /auth/login (no cookies on mobile).
 */
import { type ApiClient, ApiError, createApiClient, unwrap } from "@mp-scanner/api-client";
import type { LoginOut } from "@mp-scanner/shared-types";

export interface Session {
  server: string;
  token: string;
  expiresAt: string;
}

/** "scanner.example.com/" -> "https://scanner.example.com" */
export function normalizeServer(input: string): string {
  const trimmed = input.trim().replace(/\/+$/, "");
  if (!trimmed) return "";
  return /^https?:\/\//i.test(trimmed) ? trimmed : `https://${trimmed}`;
}

export function clientFor(server: string, token: string | null, onUnauthorized?: () => void): ApiClient {
  const client = createApiClient({ baseUrl: server, credentials: "omit" });
  client.use({
    onRequest({ request }) {
      if (token) request.headers.set("Authorization", `Bearer ${token}`);
      return request;
    },
    onResponse({ response }) {
      if (response.status === 401 && token) onUnauthorized?.();
      return response;
    },
  });
  return client;
}

export async function login(server: string, email: string, password: string): Promise<LoginOut> {
  const client = clientFor(server, null);
  try {
    return await unwrap(client.POST("/api/v1/auth/login", { body: { email, password } }));
  } catch (err) {
    if (err instanceof ApiError) throw err;
    // fetch rejects with a TypeError when the server cannot be reached.
    throw new Error(`Cannot reach ${server}. Check the server address and your connection.`);
  }
}
