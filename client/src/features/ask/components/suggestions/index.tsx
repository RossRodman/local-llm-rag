import { Chip, Stack, Typography } from "@mui/material";

import { useDocuments } from "@/hooks/useDocuments";
import { documentName } from "@/utils/format";

interface SuggestionsProps {
  onAsk: (question: string) => void;
}

export function Suggestions({ onAsk }: SuggestionsProps) {
  const { data } = useDocuments();
  const documents =
    data?.documents.filter((d) => d.status === "indexed").slice(0, 3) ?? [];

  if (documents.length === 0) return null;

  const questions = [
    ...documents.map((document) =>
      `What is "${documentName(document)}" about?`
    ),
    "What are the main conclusions?",
  ];

  return (
    <Stack spacing={1}>
      <Typography variant="overline" sx={{ color: "text.secondary" }}>
        Try
      </Typography>
      <Stack direction="row" sx={{ flexWrap: "wrap", gap: 1 }}>
        {questions.map((question) => (
          <Chip
            key={question}
            label={question}
            variant="outlined"
            onClick={() => onAsk(question)}
          />
        ))}
      </Stack>
    </Stack>
  );
}
