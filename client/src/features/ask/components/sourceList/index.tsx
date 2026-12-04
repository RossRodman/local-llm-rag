import OpenInNewRounded from "@mui/icons-material/OpenInNewRounded";
import {
  Box,
  Button,
  Card,
  Chip,
  Collapse,
  Link,
  Stack,
  Typography,
} from "@mui/material";
import { useState } from "react";

import { documentFileUrl } from "@/api";
import type { Source } from "@/types";
import { Styled } from "@/styled";
import { documentName, formatPages, plural } from "@/utils/format";

import { sourceElementId } from "../../utils";

interface SourceListProps {
  exchangeId: number;
  sources: Source[];
  cited: number[] | null;
  highlighted: number | null;
}

export function SourceList(
  { exchangeId, sources, cited, highlighted }: SourceListProps,
) {
  const [showUncited, setShowUncited] = useState(false);

  const shown = cited === null
    ? sources
    : sources.filter((source) => cited.includes(source.n));
  const uncited = cited === null
    ? []
    : sources.filter((source) => !cited.includes(source.n));

  const card = (source: Source) => (
    <SourceCard
      key={source.n}
      id={sourceElementId(exchangeId, source.n)}
      source={source}
      highlighted={highlighted === source.n}
      dimmed={cited !== null && !cited.includes(source.n)}
    />
  );

  return (
    <Stack spacing={1.5}>
      {shown.length > 0 && (
        <Stack
          component="ol"
          spacing={1.5}
          sx={{ listStyle: "none", p: 0, m: 0 }}
        >
          {shown.map(card)}
        </Stack>
      )}
      {uncited.length > 0 && (
        <>
          <Button
            size="small"
            color="inherit"
            onClick={() => setShowUncited((value) => !value)}
            sx={{ alignSelf: "flex-start", color: "text.secondary" }}
          >
            {showUncited ? "Hide" : "Show"} {plural(uncited.length, "passage")}
            {" "}
            it read but didn't cite
          </Button>
          <Collapse
            in={showUncited ||
              uncited.some((source) => source.n === highlighted)}
          >
            <Stack
              component="ol"
              spacing={1.5}
              sx={{ listStyle: "none", p: 0, m: 0 }}
            >
              {uncited.map(card)}
            </Stack>
          </Collapse>
        </>
      )}
    </Stack>
  );
}

interface SourceCardProps {
  id: string;
  source: Source;
  highlighted: boolean;
  dimmed: boolean;
}

function SourceCard({ id, source, highlighted, dimmed }: SourceCardProps) {
  const [expanded, setExpanded] = useState(false);
  const long = source.text.length > 420;

  return (
    <Card
      component="li"
      id={id}
      tabIndex={-1}
      aria-label={`Source ${source.n}`}
      sx={{
        p: 2,
        scrollMarginTop: 96,
        outline: "none",
        transition: "box-shadow 200ms, border-color 200ms",
        borderColor: highlighted ? "primary.main" : undefined,
        boxShadow: highlighted
          ? "0 0 0 3px rgb(var(--mui-palette-primary-mainChannel) / 0.25)"
          : undefined,
        opacity: dimmed ? 0.8 : 1,
      }}
    >
      <Stack
        direction="row"
        spacing={1.5}
        sx={{ alignItems: "center", mb: 1, flexWrap: "wrap" }}
      >
        <Box
          sx={[
            Styled.Mono,
            {
              display: "grid",
              placeItems: "center",
              minWidth: 26,
              height: 22,
              borderRadius: 1,
              fontSize: "0.75rem",
              fontWeight: 700,
              color: "primary.contrastText",
              bgcolor: dimmed ? "text.disabled" : "primary.main",
            },
          ]}
        >
          {source.n}
        </Box>
        <Typography
          variant="body2"
          sx={{ fontWeight: 600, minWidth: 0 }}
          noWrap
        >
          {documentName(source)}
        </Typography>
        <Link
          href={documentFileUrl(source.document_id, source.page_start)}
          target="_blank"
          rel="noreferrer"
          underline="hover"
          variant="body2"
          sx={{
            display: "inline-flex",
            alignItems: "center",
            gap: 0.5,
            flexShrink: 0,
          }}
        >
          {formatPages(source.page_start, source.page_end)}
          <OpenInNewRounded sx={{ fontSize: 14 }} />
        </Link>
        <Box sx={{ flex: 1 }} />
        <Stack direction="row" spacing={0.75}>
          {source.vector_rank !== null && (
            <Chip
              size="small"
              variant="outlined"
              label={`meaning #${source.vector_rank}`}
            />
          )}
          {source.keyword_rank !== null && (
            <Chip
              size="small"
              variant="outlined"
              label={`keywords #${source.keyword_rank}`}
            />
          )}
        </Stack>
      </Stack>
      <Typography
        variant="body2"
        sx={{
          color: "text.secondary",
          whiteSpace: "pre-wrap",
          textWrap: "pretty",
          ...(long && !expanded
            ? {
              display: "-webkit-box",
              WebkitLineClamp: 4,
              WebkitBoxOrient: "vertical",
              overflow: "hidden",
            }
            : {}),
        }}
      >
        {source.text}
      </Typography>
      {long && (
        <Button
          size="small"
          onClick={() => setExpanded((value) => !value)}
          sx={{ mt: 0.5, ml: -1 }}
        >
          {expanded ? "Show less" : "Show the whole passage"}
        </Button>
      )}
    </Card>
  );
}
