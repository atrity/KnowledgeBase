import { describe, it, expect } from "vitest";
import { themeRegistry, resolveTheme } from "../registry";

describe("theme registry", () => {
  it("resolves classic by default and for unknown names", () => {
    expect(resolveTheme("classic")).toBe(themeRegistry.classic);
    expect(resolveTheme("nope")).toBe(themeRegistry.classic);
    expect(resolveTheme(undefined)).toBe(themeRegistry.classic);
  });
});
