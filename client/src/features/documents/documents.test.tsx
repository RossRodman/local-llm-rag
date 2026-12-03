import { screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it } from "vitest";

import type { Document, DocumentDetail, DocumentList, IndexerState } from "@/types";
import { mockApi, renderRoute } from "@/test/utils";

const ONLINE = { status: "ok", uptime: 42 };
const NOW = new Date().toISOString();

const IDLE: IndexerState = {
  running: false,
  progress: null,
  last_sync: {
    started_at: NOW,
    finished_at: NOW,
    added: 2,
    updated: 0,
    unchanged: 0,
    removed: 0,
    failed: 1,
    error: null,
  },
  watch_interval: 30,
};

const PAPER: Document = {
  id: 1,
  path: "papers/rag.pdf",
  title: "Retrieval-Augmented Generation",
  pages: 19,
  chunk_count: 69,
  size_bytes: 885_323,
  status: "indexed",
  error: null,
  indexed_at: NOW,
};

const SCAN: Document = {
  id: 2,
  path: "contracts/scanned-lease.pdf",
  title: null,
  pages: 0,
  chunk_count: 0,
  size_bytes: 830,
  status: "failed",
  error: "No text found: this looks like a scanned PDF, and OCR is not supported",
  indexed_at: NOW,
};

const LIST: DocumentList = { documents: [PAPER, SCAN], indexer: IDLE };

const DETAIL: DocumentDetail = { ...PAPER, sha256: "ab".repeat(32), index_version: "v" };

describe("Documents page", () => {
  it("lists the documents with their totals", async () => {
    mockApi({ "GET /health": ONLINE, "GET /api/documents": LIST });
    renderRoute("/documents");

    const table = await screen.findByRole("table", { name: "Documents" });
    const [, paper, scan] = within(table).getAllByRole("row");
    expect(within(paper!).getByRole("link", { name: PAPER.title! })).toHaveAttribute(
      "href",
      "/documents/1",
    );
    expect(within(paper!).getByText("865 KB")).toBeInTheDocument();
    expect(within(paper!).getByText("Indexed")).toBeInTheDocument();
    expect(within(scan!).getByRole("link", { name: "scanned-lease.pdf" })).toBeInTheDocument();
    expect(within(scan!).getByText("Failed")).toBeInTheDocument();
    expect(within(scan!).getByText(/looks like a scanned PDF/)).toBeInTheDocument();

    // Totals count indexed documents only.
    const passages = screen.getByText("Passages", { selector: "dt" });
    expect(passages.nextElementSibling).toHaveTextContent("69");
    expect(screen.getByText(/Last checked just now: 2 added, 1 failed\./)).toBeInTheDocument();
    expect(screen.getByText(/checked every 30 seconds/)).toBeInTheDocument();
  });

  it("shows how far indexing has got", async () => {
    mockApi({
      "GET /health": ONLINE,
      "GET /api/documents": {
        ...LIST,
        indexer: {
          ...IDLE,
          running: true,
          progress: {
            file: "papers/rag.pdf",
            files_done: 0,
            files_total: 2,
            chunks_done: 16,
            chunks_total: 69,
          },
        },
      },
    });
    renderRoute("/documents");

    const status = await screen.findByRole("status", { name: "Indexing" });
    expect(status).toHaveTextContent("Indexing papers/rag.pdf · file 1 of 2 · 16 of 69 passages");
    expect(within(status).getByRole("progressbar")).toHaveAttribute("aria-valuenow", "23");
    expect(screen.getByRole("button", { name: "Scan now" })).toBeDisabled();
  });

  it("says why indexing stopped", async () => {
    mockApi({
      "GET /health": ONLINE,
      "GET /api/documents": {
        ...LIST,
        indexer: {
          ...IDLE,
          last_sync: { ...IDLE.last_sync!, error: "Ollama: model 'nomic-embed-text' not found" },
        },
      },
    });
    renderRoute("/documents");

    expect(
      await screen.findByText(/Indexing stopped just now: Ollama: model 'nomic-embed-text'/),
    ).toBeInTheDocument();
  });

  it("scans on request", async () => {
    const calls = mockApi({
      "GET /health": ONLINE,
      "GET /api/documents": LIST,
      "POST /api/documents/sync": { ...IDLE, running: true },
    });
    renderRoute("/documents");

    await userEvent.click(await screen.findByRole("button", { name: "Scan now" }));

    expect(calls.map((call) => call.key)).toContain("POST /api/documents/sync");
  });

  it("explains an empty folder", async () => {
    mockApi({ "GET /health": ONLINE, "GET /api/documents": { documents: [], indexer: IDLE } });
    renderRoute("/documents");

    expect(await screen.findByRole("heading", { name: "No PDFs yet" })).toBeInTheDocument();
    expect(screen.getByText("cp ~/Downloads/*.pdf documents/")).toBeInTheDocument();
  });
});

describe("Document page", () => {
  it("shows the passages with links to their pages", async () => {
    const calls = mockApi({
      "GET /health": ONLINE,
      "GET /api/documents/1": DETAIL,
      "GET /api/documents/1/passages": {
        total: 69,
        passages: [
          { ordinal: 20, page_start: 4, page_end: 5, text: "RAG combines a retriever..." },
        ],
      },
    });
    renderRoute("/documents/1?page=2");

    expect(
      await screen.findByRole("heading", { level: 1, name: PAPER.title! }),
    ).toBeInTheDocument();
    expect(screen.getByRole("link", { name: /Open PDF/ })).toHaveAttribute(
      "href",
      "/api/documents/1/file",
    );
    const passage = await screen.findByRole("listitem", { name: "Passage 21" });
    expect(within(passage).getByRole("link", { name: "Pages 4–5" })).toHaveAttribute(
      "href",
      "/api/documents/1/file#page=4",
    );
    expect(within(passage).getByText("RAG combines a retriever...")).toBeInTheDocument();
    // Page 2 of 4, 20 passages a page.
    expect(screen.getAllByRole("button", { name: "page 2" })[0]).toHaveAttribute(
      "aria-current",
      "page",
    );
    expect(calls.some((call) => call.key === "GET /api/documents/1/passages")).toBe(true);
  });

  it("says why a document failed", async () => {
    mockApi({
      "GET /health": ONLINE,
      "GET /api/documents/2": { ...DETAIL, ...SCAN },
    });
    renderRoute("/documents/2");

    expect(
      await screen.findByText(/This file could not be indexed: No text found/),
    ).toBeInTheDocument();
  });

  it("has a not-found page for an unknown document", async () => {
    mockApi({
      "GET /health": ONLINE,
      "GET /api/documents/99": Response.json({ detail: "Document not found" }, { status: 404 }),
    });
    renderRoute("/documents/99");

    expect(await screen.findByRole("heading", { name: "Document not found" })).toBeInTheDocument();
  });
});
