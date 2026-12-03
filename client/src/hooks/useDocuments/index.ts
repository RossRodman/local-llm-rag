import { keepPreviousData, useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useState } from "react";

import { api } from "@/api";
import { queryKeys } from "@/constants";

const SCAN_GRACE_MS = 5_000;

export function useDocuments() {
  const [scanRequestedAt, setScanRequestedAt] = useState(0);

  const queryClient = useQueryClient();

  const query = useQuery({
    queryKey: queryKeys.documents,
    queryFn: ({ signal }) => api.documents(signal),
    refetchInterval: (current) => {
      const running = current.state.data?.indexer.running ?? false;
      return running || Date.now() - scanRequestedAt < SCAN_GRACE_MS ? 1_500 : 10_000;
    },
  });

  const scan = useMutation({
    mutationFn: api.syncDocuments,
    onSuccess: () => {
      setScanRequestedAt(Date.now());
      void queryClient.invalidateQueries({ queryKey: queryKeys.documents });
    },
  });

  return { ...query, scan };
}

export function useDocument(id: number) {
  return useQuery({
    queryKey: queryKeys.document(id),
    queryFn: ({ signal }) => api.document(id, signal),
  });
}

export const PASSAGES_PER_PAGE = 20;

export function usePassages(id: number, page: number) {
  return useQuery({
    queryKey: queryKeys.passages(id, page),
    queryFn: ({ signal }) =>
      api.passages(id, (page - 1) * PASSAGES_PER_PAGE, PASSAGES_PER_PAGE, signal),
    placeholderData: keepPreviousData,
  });
}
