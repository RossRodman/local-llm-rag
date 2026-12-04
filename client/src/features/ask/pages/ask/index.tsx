import { Button, Stack, Typography } from "@mui/material";

import { useAsk } from "@/hooks/useAsk";
import { useChatModels } from "@/hooks/useModels";
import { Styled } from "@/styled";

import {
  AskReadiness,
  ExchangeCard,
  ModelPicker,
  QuestionForm,
  Suggestions,
} from "../../components";

export function AskPage() {
  const { exchanges, ask, stop, busy, clear } = useAsk();
  const { chatModels, defaultModel, model, pick } = useChatModels();
  const askWith = (question: string) => void ask(question, model ?? undefined);

  return (
    <Stack spacing={4}>
      <Stack spacing={1.5}>
        <Typography variant="overline" sx={Styled.Eyebrow}>
          Ask
        </Typography>
        <Typography variant="h2" component="h1">
          Ask your documents
        </Typography>
        <Typography sx={Styled.PageLead}>
          The answer comes from the passages that match your question best, by meaning and by
          keywords, and cites each one. Click a number to see the passage, and the page to open the
          PDF there.
        </Typography>
      </Stack>

      <AskReadiness />
      <QuestionForm
        busy={busy}
        onAsk={askWith}
        onStop={stop}
        controls={
          <ModelPicker
            models={chatModels}
            value={model}
            defaultModel={defaultModel}
            disabled={busy}
            onChange={pick}
          />
        }
      />

      {exchanges.length === 0 ? (
        <Suggestions onAsk={askWith} />
      ) : (
        <Stack spacing={4}>
          {exchanges.map((exchange) => (
            <ExchangeCard key={exchange.id} exchange={exchange} />
          ))}

          {!busy && (
            <Button
              color="inherit"
              onClick={clear}
              sx={{ alignSelf: "center", color: "text.secondary" }}
            >
              Clear these answers
            </Button>
          )}
        </Stack>
      )}
    </Stack>
  );
}
