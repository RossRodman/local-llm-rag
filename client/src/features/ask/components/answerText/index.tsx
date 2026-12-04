import { Box, Tooltip, Typography } from "@mui/material";
import { keyframes } from "@mui/material/styles";
import { Fragment } from "react";

import { Styled } from "@/styled";
import { splitCitations } from "@/utils/citations";

const blink = keyframes`50% { opacity: 0; }`;

interface AnswerTextProps {
  text: string;
  sourceCount: number;
  streaming: boolean;
  onCite: (n: number) => void;
}

export function AnswerText(
  { text, sourceCount, streaming, onCite }: AnswerTextProps,
) {
  return (
    <Typography
      component="div"
      sx={{
        whiteSpace: "pre-wrap",
        textWrap: "pretty",
        lineHeight: 1.75,
        fontSize: "1.0625rem",
      }}
    >
      {splitCitations(text).map((part, index) =>
        part.kind === "text" ? <Fragment key={index}>{part.text}</Fragment> : (
          part.numbers.map((n) => (
            <Citation
              key={`${index}-${n}`}
              n={n}
              valid={n >= 1 && n <= sourceCount}
              onCite={onCite}
            />
          ))
        )
      )}
      {streaming && (
        <Box
          component="span"
          aria-hidden
          sx={{
            display: "inline-block",
            width: "0.5em",
            height: "1.1em",
            ml: 0.25,
            verticalAlign: "text-bottom",
            bgcolor: "primary.main",
            animation: `${blink} 1s steps(1) infinite`,
          }}
        />
      )}
    </Typography>
  );
}

interface CitationProps {
  n: number;
  valid: boolean;
  onCite: (n: number) => void;
}

function Citation({ n, valid, onCite }: CitationProps) {
  const chip = {
    ...Styled.Mono,
    display: "inline-grid",
    placeItems: "center",
    minWidth: "1.5em",
    height: "1.4em",
    px: 0.5,
    mx: 0.25,
    border: 0,
    borderRadius: 1,
    fontSize: "0.75rem",
    fontWeight: 700,
    verticalAlign: "0.1em",
  };

  if (!valid) {
    return (
      <Tooltip title="The model cited a source it wasn't given">
        <Box
          component="span"
          aria-label={`Invalid citation ${n}`}
          sx={{
            ...chip,
            color: "error.main",
            bgcolor: "rgb(var(--mui-palette-error-mainChannel) / 0.12)",
            textDecoration: "line-through",
          }}
        >
          {n}
        </Box>
      </Tooltip>
    );
  }

  return (
    <Box
      component="button"
      type="button"
      onClick={() => onCite(n)}
      aria-label={`Source ${n}`}
      sx={{
        ...chip,
        cursor: "pointer",
        color: "primary.main",
        bgcolor: "rgb(var(--mui-palette-primary-mainChannel) / 0.12)",
        "&:hover, &:focus-visible": {
          color: "primary.contrastText",
          bgcolor: "primary.main",
        },
      }}
    >
      {n}
    </Box>
  );
}
