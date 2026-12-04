import { describe, expect, it } from "vitest";

import { splitCitations } from "./citations";

describe("splitCitations", () => {
  it("keeps text without citations whole", () => {
    expect(splitCitations("No sources here.")).toEqual([
      { kind: "text", text: "No sources here." },
    ]);
  });

  it("splits out each citation", () => {
    expect(splitCitations("Lunch is at noon [1][3]. Parking [2, 4]")).toEqual([
      { kind: "text", text: "Lunch is at noon " },
      { kind: "cite", numbers: [1] },
      { kind: "cite", numbers: [3] },
      { kind: "text", text: ". Parking " },
      { kind: "cite", numbers: [2, 4] },
    ]);
  });

  it("ignores brackets that are not citations", () => {
    expect(splitCitations("See [a] and [1-2].")).toEqual([
      { kind: "text", text: "See [a] and [1-2]." },
    ]);
  });
});
