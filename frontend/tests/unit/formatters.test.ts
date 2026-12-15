import {
  formatDuration,
  formatNumber,
  formatPercent,
  formatRelativeTime,
} from "@/lib/formatters";

describe("display formatters", () => {
  it("formats numbers and percentages consistently", () => {
    expect(formatNumber(12345.67, 1)).toBe("12,345.7");
    expect(formatPercent(87.55, 1)).toBe("87.6%");
  });

  it("formats durations with and without hours", () => {
    expect(formatDuration(65)).toBe("1m 05s");
    expect(formatDuration(3661)).toBe("1h 01m 01s");
  });

  it("formats relative times from the current clock", () => {
    const now = new Date("2026-11-26T12:00:00Z").getTime();
    jest.spyOn(Date, "now").mockReturnValue(now);
    expect(formatRelativeTime("2026-11-26T11:59:30Z")).toBe("30s ago");
    expect(formatRelativeTime("2026-11-26T11:55:00Z")).toBe("5m ago");
  });
});
