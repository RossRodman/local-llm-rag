import {
  Alert,
  Box,
  CircularProgress,
  Divider,
  Stack,
  Typography,
} from "@mui/material";
import { useEffect, useState } from "react";

import type { Exchange } from "@/hooks/useAsk";
import type { AnswerTimings } from "@/types";
import { Styled } from "@/styled";
import { plural } from "@/utils/format";

import { AnswerText } from "../answerText";
import { sourceElementId } from "../../utils";
import { SourceList } from "../sourceList";

interface ExchangeCardProps {
  exchange: Exchange;
}

export function ExchangeCard({ exchange }: ExchangeCardProps) {
  const [highlighted, setHighlighted] = useState<number | null>(null);
  const { id, question, status, sources, answer, result, error } = exchange;
  const streaming = status === "searching" || status === "answering";

  const cite = (n: number) => {
    setHighlighted(n);
    requestAnimationFrame(() => {
      const element = document.getElementById(sourceElementId(id, n));
      element?.scrollIntoView?.({ behavior: "smooth", block: "nearest" });
      element?.focus({ preventScroll: true });
    });
  };

  return (
    <Stack component="article" aria-label={question} spacing={2.5}>
      <Typography
        variant="h5"
        component="h2"
        sx={{ fontWeight: 600, whiteSpace: "pre-wrap" }}
      >
        {question}
      </Typography>

      {status === "searching" || (status === "answering" && !answer)
        ? (
          <Progress
            label={status === "searching"
              ? "Searching the documents…"
              : `Reading ${plural(sources.length, "passage")}…`}
          />
        )
        : (
          answer && (
            <AnswerText
              text={answer}
              sourceCount={sources.length}
              streaming={streaming}
              onCite={cite}
            />
          )
        )}

      {status === "stopped" && (
        <Typography variant="body2" sx={{ color: "text.secondary" }}>
          Stopped.
        </Typography>
      )}
      {error && <Alert severity="error">{error}</Alert>}
      {result && <Checks result={result} />}
      {result && <TimingLine model={result.model} timings={result.timings} />}

      {sources.length > 0 && (
        <Stack spacing={1.5}>
          <Typography variant="overline" sx={{ color: "text.secondary" }}>
            {result?.not_found ? "Closest passages found" : "Sources"}
          </Typography>
          <SourceList
            exchangeId={id}
            sources={sources}
            cited={result && !result.not_found ? result.citations : null}
            highlighted={highlighted}
          />
        </Stack>
      )}
      <Divider />
    </Stack>
  );
}

function Progress({ label }: { label: string }) {
  const seconds = useElapsedSeconds();

  return (
    <Stack
      direction="row"
      spacing={1.5}
      sx={{ alignItems: "center", color: "text.secondary" }}
    >
      <CircularProgress size={18} />
      <Typography variant="body2">{label}</Typography>
      {seconds >= 3 && (
        <Typography
          variant="body2"
          sx={[Styled.Mono, { color: "text.disabled" }]}
        >
          {seconds} s
        </Typography>
      )}
    </Stack>
  );
}

function useElapsedSeconds(): number {
  const [seconds, setSeconds] = useState(0);
  useEffect(() => {
    const started = Date.now();
    const timer = setInterval(
      () => setSeconds(Math.floor((Date.now() - started) / 1000)),
      1000,
    );
    return () => clearInterval(timer);
  }, []);
  return seconds;
}

function Checks({ result }: { result: NonNullable<Exchange["result"]> }) {
  return (
    <>
      {result.cut_off && (
        <Alert severity="warning">
          The answer was stopped at its length limit, unfinished. The model may have
          been repeating itself: try again, or pick a larger model.
        </Alert>
      )}
      <CitationCheck result={result} />
    </>
  );
}

function CitationCheck({ result }: { result: NonNullable<Exchange["result"]> }) {
  if (result.invalid_citations.length > 0) {
    const numbers = result.invalid_citations.map((n) => `[${n}]`).join(", ");
    return (
      <Alert severity="warning">
        The answer cites{" "}
        {numbers}, which matches none of the passages it was given. Don't rely
        on that part.
      </Alert>
    );
  }
  if (!result.not_found && result.citations.length === 0) {
    return (
      <Alert severity="warning">
        This answer cites no source. Check it against the passages below.
      </Alert>
    );
  }
  return null;
}

function seconds(ms: number): string {
  return `${(ms / 1000).toFixed(1)} s`;
}

function TimingLine(
  { model, timings }: { model: string; timings: AnswerTimings },
) {
  const parts = [
    model,
    `search ${seconds(timings.retrieval_ms)}`,
    timings.first_token_ms !== null &&
    `first word ${seconds(timings.first_token_ms)}`,
    timings.tokens_per_second !== null &&
    `${timings.tokens_per_second} tokens/s`,
    `total ${seconds(timings.total_ms)}`,
  ].filter(Boolean);

  return (
    <Box>
      <Typography
        variant="caption"
        sx={[Styled.Mono, { color: "text.disabled" }]}
      >
        {parts.join(" · ")}
      </Typography>
    </Box>
  );
}
