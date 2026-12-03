import { screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it } from "vitest";

import type { SystemStatus } from "@/types";
import { mockApi, renderRoute } from "@/test/utils";

const ONLINE = { status: "ok", uptime: 42 };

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

describe("App", () => {
  it("walks through how a question is answered", () => {
    mockApi({ "GET /health": ONLINE, "GET /api/status": READY });
    renderRoute("/");

    expect(
      screen.getByRole("heading", { level: 1, name: "Ask your PDFs. Offline." }),
    ).toBeInTheDocument();
    for (const step of ["Your folder", "Read and split", "Embed", "Retrieve"]) {
      expect(screen.getByRole("heading", { level: 3, name: step })).toBeInTheDocument();
    }
  });

  it("shows every part as ready", async () => {
    mockApi({ "GET /health": ONLINE, "GET /api/status": READY });
    renderRoute("/");

    expect(await screen.findByText(/^Ready: everything runs locally/)).toBeInTheDocument();
    const ollama = screen.getByRole("listitem", { name: "Ollama" });
    expect(within(ollama).getByText("Ollama 0.13.0")).toBeInTheDocument();
    expect(within(ollama).getByText("Ready")).toBeInTheDocument();
  });

  it("says which model to download", async () => {
    mockApi({
      "GET /health": ONLINE,
      "GET /api/status": {
        ...READY,
        status: "degraded",
        models: [READY.models[0], { ...READY.models[1], installed: false }],
      },
    });
    renderRoute("/");

    expect(await screen.findByText("Not ready yet: 1 of 4 parts need attention.")).toBeVisible();
    const model = screen.getByRole("listitem", { name: "Embedding model" });
    expect(within(model).getByText("Not downloaded")).toBeInTheDocument();
    expect(
      within(model).getByText("docker compose exec ollama ollama pull nomic-embed-text"),
    ).toBeInTheDocument();
  });

  it("says when the API server can't be reached", async () => {
    mockApi({
      "GET /health": new Response("Bad gateway", { status: 502 }),
      "GET /api/status": new Response("Bad gateway", { status: 502 }),
    });
    renderRoute("/");

    expect(await screen.findByText("Server offline")).toBeInTheDocument();
    expect(
      await screen.findByText(/Can't reach the API server/, {}, { timeout: 5000 }),
    ).toBeVisible();
  });

  it("shows the server as online", async () => {
    mockApi({ "GET /health": ONLINE, "GET /api/status": READY });
    renderRoute("/");

    expect(await screen.findByText("Server online")).toBeInTheDocument();
  });

  it("switches between light and dark mode", async () => {
    mockApi({ "GET /health": ONLINE, "GET /api/status": READY });
    renderRoute("/");

    await userEvent.click(screen.getByRole("button", { name: "Switch to dark mode" }));
    expect(document.documentElement).toHaveAttribute("data-color-scheme", "dark");

    await userEvent.click(screen.getByRole("button", { name: "Switch to light mode" }));
    expect(document.documentElement).toHaveAttribute("data-color-scheme", "light");
  });

  it("marks the current page in the sidebar", () => {
    mockApi({ "GET /health": ONLINE, "GET /api/status": READY });
    renderRoute("/");

    const links = screen.getAllByRole("link", { name: "Overview" });
    expect(links.length).toBeGreaterThan(0);
    for (const link of links) expect(link).toHaveClass("active");
  });

  it("has a not-found page", () => {
    mockApi({ "GET /health": ONLINE, "GET /api/status": READY });
    renderRoute("/nowhere");

    expect(screen.getByRole("heading", { name: "Page not found" })).toBeInTheDocument();
    expect(screen.getByRole("link", { name: "Back to the overview" })).toHaveAttribute("href", "/");
  });
});
