import { describe, it, expect } from "vitest";
import { router } from "../index";

describe("router", () => {
  it("resolves the home route at /", () => {
    const resolved = router.resolve("/");
    expect(resolved.name).toBe("home");
  });
});
