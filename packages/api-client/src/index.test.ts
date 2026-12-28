import { describe, expect, it } from "vitest";
import { ApiError, createApiClient, fieldErrors, unwrap } from "./index";

function fakeFetch(status: number, body: unknown) {
  return async () =>
    new Response(JSON.stringify(body), {
      status,
      headers: { "content-type": "application/json" },
    });
}

describe("api-client", () => {
  it("returns data on success", async () => {
    const api = createApiClient({ baseUrl: "http://x", fetch: fakeFetch(200, [{ id: "mock" }]) });
    const data = await unwrap(api.GET("/api/v1/marketplaces"));
    expect(data).toEqual([{ id: "mock" }]);
  });

  it("throws ApiError with the API error format", async () => {
    const body = {
      error: {
        code: "validation_error",
        message: "Request validation failed",
        details: [{ loc: ["body", "price_min"], msg: "Value error, too big" }],
        request_id: "abc",
      },
    };
    const api = createApiClient({ baseUrl: "http://x", fetch: fakeFetch(422, body) });
    const err = await unwrap(api.GET("/api/v1/marketplaces")).catch((e: unknown) => e);
    expect(err).toBeInstanceOf(ApiError);
    const apiErr = err as ApiError;
    expect(apiErr.status).toBe(422);
    expect(apiErr.code).toBe("validation_error");
    expect(apiErr.requestId).toBe("abc");
    expect(fieldErrors(apiErr)).toEqual({ price_min: "too big" });
  });

  it("flags unauthorized responses", async () => {
    const body = { error: { code: "unauthorized", message: "Authentication required" } };
    const api = createApiClient({ baseUrl: "http://x", fetch: fakeFetch(401, body) });
    const err = (await unwrap(api.GET("/api/v1/auth/me")).catch((e: unknown) => e)) as ApiError;
    expect(err.isUnauthorized).toBe(true);
  });
});
