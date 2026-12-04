export const queryKeys = {
  health: ["health"] as const,
  status: ["status"] as const,
  models: ["models"] as const,
  documents: ["documents"] as const,
  document: (id: number) => ["documents", id] as const,
  passages: (id: number, page: number) => ["documents", id, "passages", page] as const,
};
