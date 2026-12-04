import { useCallback, useEffect, useRef, useState } from "react";

import { type AnswerEvent, type AnswerResult, api, type Source } from "@/api";

export type ExchangeStatus =
  | "searching"
  | "answering"
  | "done"
  | "stopped"
  | "error";

export interface Exchange {
  id: number;
  question: string;
  status: ExchangeStatus;
  sources: Source[];
  answer: string;
  result: AnswerResult | null;
  error: string | null;
}

function applyEvent(exchange: Exchange, event: AnswerEvent): Exchange {
  switch (event.type) {
    case "sources":
      return { ...exchange, sources: event.sources, status: "answering" };
    case "token":
      return { ...exchange, answer: exchange.answer + event.text };
    case "done": {
      const { type: _, ...result } = event;
      return { ...exchange, answer: event.answer, result, status: "done" };
    }
    case "error":
      return { ...exchange, error: event.message, status: "error" };
  }
}

export function useAsk() {
  const [exchanges, setExchanges] = useState<Exchange[]>([]);

  const controller = useRef<AbortController | null>(null);
  const nextId = useRef(1);

  const update = useCallback(
    (id: number, change: (exchange: Exchange) => Exchange) => {
      setExchanges((current) =>
        current.map((item) => (item.id === id ? change(item) : item))
      );
    },
    [],
  );

  const stop = useCallback(() => controller.current?.abort(), []);

  const ask = useCallback(
    async (question: string) => {
      controller.current?.abort();
      const abort = new AbortController();
      controller.current = abort;

      const id = nextId.current++;
      setExchanges((current) => [
        {
          id,
          question,
          status: "searching",
          sources: [],
          answer: "",
          result: null,
          error: null,
        },
        ...current,
      ]);

      try {
        await api.ask(
          question,
          (event) => update(id, (item) => applyEvent(item, event)),
          abort.signal,
        );

        update(
          id,
          (item) =>
            item.status === "done" || item.status === "error"
              ? item
              : {
                ...item,
                status: "error",
                error: "The answer was cut off; try again",
              },
        );
      } catch (error) {
        update(
          id,
          (item) =>
            abort.signal.aborted
              ? { ...item, status: "stopped" }
              : { ...item, status: "error", error: (error as Error).message },
        );
      } finally {
        if (controller.current === abort) controller.current = null;
      }
    },
    [update],
  );

  useEffect(() => () => controller.current?.abort(), []);

  const busy = exchanges.some((item) =>
    item.status === "searching" || item.status === "answering"
  );

  return { exchanges, ask, stop, busy, clear: () => setExchanges([]) };
}
