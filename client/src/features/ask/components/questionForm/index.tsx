import SendRounded from "@mui/icons-material/SendRounded";
import StopRounded from "@mui/icons-material/StopRounded";
import { Button, Card, InputBase, Stack, Typography } from "@mui/material";
import { useState, type FormEvent, type KeyboardEvent, type ReactNode } from "react";

export const MAX_QUESTION_LENGTH = 2000;

interface QuestionFormProps {
  busy: boolean;
  onAsk: (question: string) => void;
  onStop: () => void;
  controls?: ReactNode;
}

export function QuestionForm({ busy, onAsk, onStop, controls }: QuestionFormProps) {
  const [question, setQuestion] = useState("");
  const trimmed = question.trim();

  const submit = (event?: FormEvent) => {
    event?.preventDefault();
    if (!trimmed || busy) return;
    onAsk(trimmed);
    setQuestion("");
  };

  const onKeyDown = (event: KeyboardEvent) => {
    if (event.key === "Enter" && !event.shiftKey && !event.nativeEvent.isComposing) {
      event.preventDefault();
      submit();
    }
  };

  return (
    <Card component="form" onSubmit={submit} sx={{ p: 2 }}>
      <InputBase
        value={question}
        onChange={(event) => setQuestion(event.target.value)}
        onKeyDown={onKeyDown}
        placeholder="Ask a question about your documents…"
        multiline
        minRows={2}
        maxRows={8}
        fullWidth
        autoFocus
        slotProps={{ input: { "aria-label": "Question", maxLength: MAX_QUESTION_LENGTH } }}
        sx={{ fontSize: "1.0625rem", px: 0.5 }}
      />
      <Stack direction="row" spacing={2} sx={{ alignItems: "center", mt: 1.5 }}>
        <Typography variant="caption" sx={{ color: "text.disabled", flex: 1 }}>
          Enter to ask · Shift+Enter for a new line
        </Typography>
        {controls}
        {busy ? (
          <Button variant="outlined" color="inherit" startIcon={<StopRounded />} onClick={onStop}>
            Stop
          </Button>
        ) : (
          <Button type="submit" variant="contained" endIcon={<SendRounded />} disabled={!trimmed}>
            Ask
          </Button>
        )}
      </Stack>
    </Card>
  );
}
