import { useQuery } from "@tanstack/react-query";
import { useState } from "react";

import { api } from "@/api";
import { queryKeys } from "@/constants";

const STORAGE_KEY = "folio.chatModel";

function stored(): string | null {
  try {
    return localStorage.getItem(STORAGE_KEY);
  } catch {
    return null;
  }
}

export function useChatModels() {
  const [picked, setPicked] = useState<string | null>(stored);

  const query = useQuery({
    queryKey: queryKeys.models,
    queryFn: ({ signal }) => api.models(signal),
    refetchInterval: 30_000,
  });

  const chatModels = query.data?.models.filter((model) => model.chat) ?? [];
  const defaultModel = query.data?.chat_model ?? null;
  const model = chatModels.some((item) => item.name === picked) ? picked : defaultModel;

  const pick = (name: string) => {
    setPicked(name);
    try {
      localStorage.setItem(STORAGE_KEY, name);
    } catch {
      // Private browsing: remembered for this visit only.
    }
  };

  return { ...query, chatModels, defaultModel, model, pick };
}
