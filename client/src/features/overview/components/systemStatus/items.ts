import type { Component, Model, SystemStatus } from "@/types";

export type ItemState = "ready" | "down" | "missing" | "unknown";

export interface StatusItem {
  key: string;
  title: string;
  state: ItemState;
  detail: string;
  hint?: { text: string; command: string };
}

const COMPONENT_TITLES: Record<Component["name"], string> = {
  database: "Postgres + pgvector",
  ollama: "Ollama",
};

const COMPONENT_SERVICES: Record<Component["name"], string> = {
  database: "db",
  ollama: "ollama",
};

const MODEL_TITLES: Record<Model["role"], string> = {
  chat: "Chat model",
  embeddings: "Embedding model",
};

function componentItem(component: Component): StatusItem {
  const title = COMPONENT_TITLES[component.name];

  if (component.ok) {
    return { key: component.name, title, state: "ready", detail: component.version ?? "Running" };
  }

  return {
    key: component.name,
    title,
    state: "down",
    detail: component.error ?? "Not responding",
    hint: {
      text: "Check that the container is running:",
      command: `docker compose up -d ${COMPONENT_SERVICES[component.name]}`,
    },
  };
}

function modelItem(model: Model): StatusItem {
  const base = { key: `model-${model.role}`, title: MODEL_TITLES[model.role], detail: model.name };

  if (model.installed === true) return { ...base, state: "ready" };
  if (model.installed === null) return { ...base, state: "unknown" };

  return {
    ...base,
    state: "missing",
    hint: {
      text: "Download it once, with internet:",
      command: `docker compose exec ollama ollama pull ${model.name}`,
    },
  };
}

export function statusItems(status: SystemStatus): StatusItem[] {
  return [...status.components.map(componentItem), ...status.models.map(modelItem)];
}
