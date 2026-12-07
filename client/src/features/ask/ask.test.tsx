import { screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { beforeEach, describe, expect, it } from "vitest";

import type { AnswerEvent, Document, DocumentList, ModelList, Source, SystemStatus } from "@/types";
import { mockApi, ndjsonResponse, renderRoute } from "@/test/utils";

const NOW = new Date().toISOString();

const PAPER: Document = {
  id: 1,
  path: "papers/attention.pdf",
  title: "Attention Is All You Need",
  pages: 15,
  chunk_count: 39,
  size_bytes: 2_215_244,
  status: "indexed",
  error: null,
  indexed_at: NOW,
};

const DOCUMENTS: DocumentList = {
  documents: [PAPER],
  indexer: { running: false, progress: null, last_sync: null, watch_interval: 30 },
};

const READY: SystemStatus = {
  status: "ok",
  components: [],
  models: [
    { role: "chat", name: "llama3.2:3b", installed: true },
    { role: "embeddings", name: "nomic-embed-text", installed: true },
  ],
};

function source(n: number, text: string, page: number): Source {
  return {
    n,
    chunk_id: n,
    document_id: 1,
    path: PAPER.path,
    title: PAPER.title,
    page_start: page,
    page_end: page,
    text,
    score: 0.03,
    vector_rank: n,
    keyword_rank: n === 1 ? 1 : null,
    similarity: 0.7,
  };
}

const SOURCES = [
  source(1, "The encoder is composed of a stack of N = 6 identical layers.", 3),
  source(2, "We trained on the WMT 2014 English-German dataset.", 7),
];

function answer(text: string, extra: Partial<Extract<AnswerEvent, { type: "done" }>> = {}) {
  const events: AnswerEvent[] = [
    { type: "sources", sources: SOURCES },
    ...text.match(/.{1,6}/g)!.map((piece) => ({ type: "token" as const, text: piece })),
    {
      type: "done",
      answer: text,
      model: "llama3.2:3b",
      citations: [1],
      invalid_citations: [],
      not_found: false,
      cut_off: false,
      timings: {
        retrieval_ms: 120,
        first_token_ms: 2_400,
        total_ms: 5_100,
        prompt_tokens: 600,
        answer_tokens: 40,
        tokens_per_second: 14.2,
      },
      ...extra,
    },
  ];
  return () => ndjsonResponse(events);
}

function mockAsk(ask: unknown, overrides: Record<string, unknown> = {}) {
  return mockApi({
    "GET /health": { status: "ok", uptime: 1 },
    "GET /api/status": READY,
    "GET /api/documents": DOCUMENTS,
    "POST /api/ask": ask,
    ...overrides,
  });
}

async function askQuestion(question: string) {
  const user = userEvent.setup();
  await user.type(screen.getByRole("textbox", { name: "Question" }), `${question}{Enter}`);
  return user;
}

const MODELS: ModelList = {
  chat_model: "llama3.2:3b",
  embed_model: "nomic-embed-text:latest",
  answer_passages: 6,
  chat_context: 8192,
  models: [
    {
      name: "llama3.2:3b",
      family: "llama",
      parameter_size: "3.2B",
      quantization: "Q4_K_M",
      size_bytes: 2_019_393_189,
      chat: true,
    },
    {
      name: "nomic-embed-text:latest",
      family: "nomic-bert",
      parameter_size: "137M",
      quantization: "F16",
      size_bytes: 274_302_450,
      chat: false,
    },
    {
      name: "qwen2.5:7b",
      family: "qwen2",
      parameter_size: "7.6B",
      quantization: "Q4_K_M",
      size_bytes: 4_683_087_332,
      chat: true,
    },
  ],
};

describe("Ask page", () => {
  beforeEach(() => localStorage.clear());

  it("streams the answer with its citations linked to the passages", async () => {
    const calls = mockAsk(answer("The encoder has six layers [1]."));
    renderRoute("/ask");

    const user = await askQuestion("How many layers?");

    const article = await screen.findByRole("article", { name: "How many layers?" });
    await within(article).findByText(/llama3\.2:3b · search 0\.1 s · first word 2\.4 s/);
    expect(article).toHaveTextContent("The encoder has six layers 1.");
    expect(calls.find((call) => call.key === "POST /api/ask")?.body).toEqual({
      question: "How many layers?",
    });

    // The cited passage is shown; the other one is folded away.
    const cited = within(article).getByRole("listitem", { name: "Source 1" });
    expect(cited).toHaveTextContent("Attention Is All You Need");
    expect(cited).toHaveTextContent("meaning #1");
    expect(cited).toHaveTextContent("keywords #1");
    expect(within(cited).getByRole("link", { name: /Page 3/ })).toHaveAttribute(
      "href",
      "/api/documents/1/file#page=3",
    );
    expect(within(article).getByLabelText("Source 2")).not.toBeVisible();

    await user.click(within(article).getByRole("button", { name: "Source 1" }));
    await waitFor(() => expect(cited).toHaveFocus());

    await user.click(within(article).getByRole("button", { name: /1 passage it read but didn't/ }));
    await waitFor(() =>
      expect(within(article).getByRole("listitem", { name: "Source 2" })).toBeVisible(),
    );
  });

  it("answers with the chat model picked, and remembers it", async () => {
    const calls = mockAsk(answer("Six layers [1].", { model: "qwen2.5:7b" }), {
      "GET /api/models": MODELS,
    });
    renderRoute("/ask");
    const user = userEvent.setup();

    await user.click(await screen.findByRole("combobox", { name: "Model" }));
    const options = screen.getAllByRole("option").map((option) => option.textContent);
    expect(options).toEqual(["llama3.2:3b3.2B · 1.9 GB · default", "qwen2.5:7b7.6B · 4.4 GB"]);
    await user.click(screen.getByRole("option", { name: /qwen2\.5:7b/ }));
    await askQuestion("How many layers?");

    await screen.findByText(/qwen2\.5:7b · search/);
    expect(calls.find((call) => call.key === "POST /api/ask")?.body).toEqual({
      question: "How many layers?",
      model: "qwen2.5:7b",
    });
    expect(localStorage.getItem("folio.chatModel")).toBe("qwen2.5:7b");
  });

  it("flags a citation that matches no passage", async () => {
    mockAsk(answer("Six layers [1][7].", { invalid_citations: [7] }));
    renderRoute("/ask");

    await askQuestion("How many layers?");

    expect(await screen.findByText(/cites \[7\], which matches none/)).toBeInTheDocument();
    expect(screen.getByLabelText("Invalid citation 7")).toBeInTheDocument();
  });

  it("warns about an answer without citations", async () => {
    mockAsk(answer("Six layers.", { citations: [] }));
    renderRoute("/ask");

    await askQuestion("How many layers?");

    expect(await screen.findByText(/This answer cites no source/)).toBeInTheDocument();
  });

  it("says when the answer was stopped at its length limit", async () => {
    mockAsk(answer("Six layers [1], six layers [1], six", { cut_off: true }));
    renderRoute("/ask");

    await askQuestion("How many layers?");

    expect(await screen.findByText(/stopped at its length limit/)).toBeInTheDocument();
  });

  it("shows Ollama's error", async () => {
    mockAsk(() =>
      ndjsonResponse([
        { type: "sources", sources: SOURCES },
        { type: "error", message: "Ollama: model 'llama3.2:3b' not found" },
      ]),
    );
    renderRoute("/ask");

    await askQuestion("How many layers?");

    expect(await screen.findByRole("alert")).toHaveTextContent("model 'llama3.2:3b' not found");
  });

  it("suggests a first question", async () => {
    mockAsk(answer("It is about the Transformer [1]."));
    renderRoute("/ask");
    const user = userEvent.setup();

    await user.click(await screen.findByText('What is "Attention Is All You Need" about?'));

    expect(
      await screen.findByRole("article", { name: 'What is "Attention Is All You Need" about?' }),
    ).toBeInTheDocument();
  });

  it("says what is missing before a question can be answered", async () => {
    mockAsk(answer("Unused."), {
      "GET /api/documents": { ...DOCUMENTS, documents: [] },
      "GET /api/status": {
        ...READY,
        models: [{ role: "chat", name: "qwen2.5:7b", installed: false }],
      },
    });
    renderRoute("/ask");

    expect(await screen.findByText(/No documents are indexed yet/)).toBeInTheDocument();
    expect(await screen.findByText(/qwen2\.5:7b/)).toBeInTheDocument();
    expect(screen.getByText("docker compose run --rm models")).toBeInTheDocument();
    expect(screen.getByRole("link", { name: "Go to Documents" })).toHaveAttribute(
      "href",
      "/documents",
    );
  });
});
