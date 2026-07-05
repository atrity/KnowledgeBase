import { describe, it, expect, beforeEach } from "vitest";
import { apiClient, setAccessToken } from "../client";

describe("apiClient", () => {
  beforeEach(() => {
    setAccessToken(null);
  });

  it("attaches the Authorization header when an access token is set", () => {
    setAccessToken("abc123");
    const config = apiClient.defaults.headers.common as Record<string, string>;
    expect(config["Authorization"]).toBe("Bearer abc123");
  });

  it("removes the Authorization header when token is cleared", () => {
    setAccessToken("abc123");
    setAccessToken(null);
    const config = apiClient.defaults.headers.common as Record<string, string>;
    expect(config["Authorization"]).toBeUndefined();
  });
});
