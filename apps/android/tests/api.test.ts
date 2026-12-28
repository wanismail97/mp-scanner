import { unwrap } from "@mp-scanner/api-client";
import { clientFor, login, normalizeServer } from "@/services/api";

function jsonResponse(status: number, body: unknown): Response {
  return new Response(JSON.stringify(body), { status, headers: { "Content-Type": "application/json" } });
}

const realFetch = global.fetch;
afterEach(() => {
  global.fetch = realFetch;
});

describe("normalizeServer", () => {
  it.each([
    ["scanner.example.com", "https://scanner.example.com"],
    ["  https://scanner.example.com/ ", "https://scanner.example.com"],
    ["http://192.168.1.10:8080//", "http://192.168.1.10:8080"],
    ["", ""],
  ])("%p -> %p", (input, out) => {
    expect(normalizeServer(input)).toBe(out);
  });
});

describe("clientFor", () => {
  it("sends the Bearer token and no cookies", async () => {
    const fetchMock = jest.fn(async (_req: Request) =>
      jsonResponse(200, { id: "u1", email: "a@b.c", display_name: null, last_login_at: null }),
    );
    global.fetch = fetchMock as unknown as typeof fetch;
    const api = clientFor("https://srv", "tok-123");
    await unwrap(api.GET("/api/v1/auth/me"));
    const req = fetchMock.mock.calls[0]?.[0] as Request;
    expect(req.url).toBe("https://srv/api/v1/auth/me");
    expect(req.headers.get("Authorization")).toBe("Bearer tok-123");
    expect(req.credentials).toBe("omit");
  });

  it("reports an expired session on 401", async () => {
    global.fetch = jest.fn(async () =>
      jsonResponse(401, { error: { code: "unauthorized", message: "Not authenticated" } }),
    ) as unknown as typeof fetch;
    const onUnauthorized = jest.fn();
    const api = clientFor("https://srv", "old", onUnauthorized);
    await expect(unwrap(api.GET("/api/v1/auth/me"))).rejects.toMatchObject({ status: 401 });
    expect(onUnauthorized).toHaveBeenCalledTimes(1);
  });
});

describe("login", () => {
  it("returns the token on success", async () => {
    global.fetch = jest.fn(async () =>
      jsonResponse(200, {
        user: { id: "u1" },
        access_token: "t",
        token_type: "bearer",
        expires_at: "2030-01-01T00:00:00Z",
      }),
    ) as unknown as typeof fetch;
    await expect(login("https://srv", "a@b.c", "pw")).resolves.toMatchObject({ access_token: "t" });
  });

  it("surfaces the API error message", async () => {
    global.fetch = jest.fn(async () =>
      jsonResponse(401, { error: { code: "invalid_credentials", message: "Invalid email or password" } }),
    ) as unknown as typeof fetch;
    await expect(login("https://srv", "a@b.c", "bad")).rejects.toThrow("Invalid email or password");
  });

  it("explains an unreachable server", async () => {
    global.fetch = jest.fn(async () => {
      throw new TypeError("Network request failed");
    }) as unknown as typeof fetch;
    await expect(login("https://nowhere", "a@b.c", "pw")).rejects.toThrow("Cannot reach https://nowhere");
  });
});
