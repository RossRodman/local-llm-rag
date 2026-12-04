import { describe, expect, it } from "vitest";

import { api, ApiError, describeError, type AnswerEvent } from "@/api";
import { mockApi, ndjsonResponse } from "@/test/utils";

describe("describeError", () => {
  it("reads the server's error message", () => {
    expect(describeError({ detail: "Not Found" })).toBe("Not Found");
    expect(describeError({ error: "Unauthorized" })).toBe("Unauthorized");
    expect(describeError({ message: "Route GET:/x not found" })).toBe("Route GET:/x not found");
  });

  it("ignores anything else", () => {
    expect(describeError(null)).toBeNull();
    expect(describeError({ message: 42 })).toBeNull();
    expect(describeError({ detail: [{ msg: "field required" }] })).toBeNull();
    expect(describeError("oops")).toBeNull();
  });
});

describe("api", () => {
  it("returns the parsed body", async () => {
    mockApi({ "GET /health": { status: "ok", uptime: 12 } });
    await expect(api.health()).resolves.toEqual({ status: "ok", uptime: 12 });
  });

  it("throws an ApiError with the server's message", async () => {
    mockApi({
      "GET /health": Response.json({ detail: "Server is starting" }, { status: 503 }),
    });
    const error = await api.health().catch((caught: unknown) => caught);

    expect(error).toBeInstanceOf(ApiError);
    expect(error).toMatchObject({ status: 503, message: "Server is starting" });
  });

  it("falls back to the method, path and status", async () => {
    mockApi({ "GET /health": new Response("Bad gateway", { status: 502 }) });
    await expect(api.health()).rejects.toThrow("GET /health failed (502)");
  });
});

describe("api.ask", () => {
  it("passes on each event as it arrives, even when lines are cut in pieces", async () => {
    const events: AnswerEvent[] = [
      { type: "sources", sources: [] },
      { type: "token", text: "Noon " },
      { type: "token", text: "[1]." },
      { type: "error", message: "Ollama: out of memory" },
    ];
    const calls = mockApi({ "POST /api/ask": () => ndjsonResponse(events, 5) });

    const received: AnswerEvent[] = [];
    await api.ask("When is lunch?", (event) => received.push(event));

    expect(received).toEqual(events);
    expect(calls).toEqual([{ key: "POST /api/ask", body: { question: "When is lunch?" } }]);
  });

  it("throws the server's message when the question is refused", async () => {
    mockApi({ "POST /api/ask": Response.json({ detail: "Too long" }, { status: 422 }) });

    await expect(api.ask("?", () => undefined)).rejects.toThrow("Too long");
  });
});
