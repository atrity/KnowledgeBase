import { describe, it, expect } from "vitest";
import { formatDateTime } from "../dateFormat";

describe("formatDateTime", () => {
  it("formats an ISO string as dd/MM/yyyy hh:mm AM/PM", () => {
    expect(formatDateTime("2026-07-05T13:45:00")).toBe("05/07/2026 01:45 PM");
  });

  it("formats midnight as 12:00 AM", () => {
    expect(formatDateTime("2026-01-09T00:00:00")).toBe("09/01/2026 12:00 AM");
  });

  it("formats noon as 12:00 PM", () => {
    expect(formatDateTime("2026-01-09T12:00:00")).toBe("09/01/2026 12:00 PM");
  });

  it("pads single-digit day, month, hour, and minute", () => {
    expect(formatDateTime("2026-02-03T04:05:00")).toBe("03/02/2026 04:05 AM");
  });
});
