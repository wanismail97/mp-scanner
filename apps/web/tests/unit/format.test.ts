import { describe, expect, it } from "vitest";
import { formatDuration, formatElapsed, formatMoney, formatRelative, titleCase } from "~/services/format";

const nb = (s: string) => s.replace(/\u00a0/g, " ");

describe("format", () => {
  it("formats money with MYR and drops .00", () => {
    expect(nb(formatMoney("3500.00"))).toBe("RM 3,500");
    expect(nb(formatMoney("3499.5"))).toBe("RM 3,499.50");
    expect(formatMoney(null)).toBe("—");
  });

  it("formats durations", () => {
    expect(formatDuration(300)).toBe("5 min");
    expect(formatDuration(21600)).toBe("6 h");
    expect(formatDuration(86400)).toBe("24 h");
    expect(formatDuration(259200)).toBe("3 days");
    expect(formatDuration(null)).toBe("Until stopped");
  });

  it("formats relative times", () => {
    const now = new Date("2026-12-28T12:00:00Z");
    expect(formatRelative("2026-12-28T11:59:50Z", now)).toBe("just now");
    expect(formatRelative("2026-12-28T12:05:00Z", now)).toBe("in 5 minutes");
    expect(formatRelative("2026-12-28T09:00:00Z", now)).toBe("3 hours ago");
  });

  it("formats elapsed and labels", () => {
    expect(formatElapsed("2026-12-28T12:00:00Z", "2026-12-28T12:00:02.5Z")).toBe("2.5 s");
    expect(formatElapsed(null, null)).toBe("—");
    expect(titleCase("price_drop")).toBe("Price drop");
  });
});
