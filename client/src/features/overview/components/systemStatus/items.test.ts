import { describe, expect, it } from "vitest";

import type { SystemStatus } from "@/types";

import { statusItems } from "./items";

const READY: SystemStatus = {
  status: "ok",
  components: [
    { name: "database", ok: true, version: "PostgreSQL 17.6, pgvector 0.8.1", error: null },
    { name: "ollama", ok: true, version: "Ollama 0.13.0", error: null },
  ],
  models: [
    { role: "chat", name: "llama3.2:3b", installed: true },
    { role: "embeddings", name: "nomic-embed-text", installed: true },
  ],
};

describe("statusItems", () => {
  it("lists the two services and the two models", () => {
    expect(statusItems(READY)).toEqual([
      {
        key: "database",
        title: "Postgres + pgvector",
        state: "ready",
        detail: "PostgreSQL 17.6, pgvector 0.8.1",
      },
      { key: "ollama", title: "Ollama", state: "ready", detail: "Ollama 0.13.0" },
      { key: "model-chat", title: "Chat model", state: "ready", detail: "llama3.2:3b" },
      {
        key: "model-embeddings",
        title: "Embedding model",
        state: "ready",
        detail: "nomic-embed-text",
      },
    ]);
  });

  it("says how to start a service that is down", () => {
    const [database] = statusItems({
      ...READY,
      components: [
        { name: "database", ok: false, version: null, error: "Postgres is unreachable" },
        READY.components[1]!,
      ],
    });

    expect(database).toMatchObject({
      state: "down",
      detail: "Postgres is unreachable",
      hint: { command: "docker compose up -d db" },
    });
  });

  it("says how to download a missing model", () => {
    const items = statusItems({
      ...READY,
      models: [
        { role: "chat", name: "qwen3:8b", installed: false },
        { role: "embeddings", name: "nomic-embed-text", installed: null },
      ],
    });

    expect(items[2]).toMatchObject({
      state: "missing",
      hint: { command: "docker compose exec ollama ollama pull qwen3:8b" },
    });
    expect(items[3]).toMatchObject({ state: "unknown" });
    expect(items[3]).not.toHaveProperty("hint");
  });
});
