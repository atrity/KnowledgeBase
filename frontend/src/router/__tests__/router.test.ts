import { describe, it, expect } from "vitest";
import { router } from "../index";

describe("router", () => {
  it("resolves the home route at /", () => {
    const resolved = router.resolve("/");
    expect(resolved.name).toBe("home");
  });

  it("marks the public-facing routes with meta.public", () => {
    expect(router.resolve("/").meta.public).toBe(true);
    expect(router.resolve("/search").meta.public).toBe(true);
    expect(router.resolve("/pages/some-slug").meta.public).toBe(true);
  });

  it("does not mark the login route as public", () => {
    expect(router.resolve("/login").meta.public).toBeUndefined();
  });
});
