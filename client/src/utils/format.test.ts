import { describe, expect, it } from "vitest";

import { documentName, formatBytes, formatPages, formatRelative, plural } from "./format";

describe("formatBytes", () => {
  it.each([
    [0, "0 B"],
    [830, "830 B"],
    [2048, "2.0 KB"],
    [885_323, "865 KB"],
    [2_215_244, "2.1 MB"],
  ])("%i bytes is %s", (bytes, text) => {
    expect(formatBytes(bytes)).toBe(text);
  });
});

describe("formatRelative", () => {
  const now = new Date("2026-12-03T12:00:00Z");

  it.each([
    ["2026-12-03T11:59:55Z", "just now"],
    ["2026-12-03T11:59:30Z", "30 seconds ago"],
    ["2026-12-03T11:55:00Z", "5 minutes ago"],
    ["2026-12-03T09:00:00Z", "3 hours ago"],
    ["2026-12-02T12:00:00Z", "yesterday"],
    ["2026-10-01T12:00:00Z", "2 months ago"],
  ])("%s is %s", (iso, text) => {
    expect(formatRelative(iso, now)).toBe(text);
  });
});

describe("formatPages", () => {
  it("names one page or a range", () => {
    expect(formatPages(3, 3)).toBe("Page 3");
    expect(formatPages(3, 4)).toBe("Pages 3–4");
  });
});

describe("plural", () => {
  it("counts", () => {
    expect(plural(1, "page")).toBe("1 page");
    expect(plural(1200, "passage")).toBe("1,200 passages");
    expect(plural(0, "match", "matches")).toBe("0 matches");
  });
});

describe("documentName", () => {
  it("prefers the PDF's title, then the file name", () => {
    expect(documentName({ path: "a/b/lease.pdf", title: "Lease" })).toBe("Lease");
    expect(documentName({ path: "a/b/lease.pdf", title: null })).toBe("lease.pdf");
  });
});
