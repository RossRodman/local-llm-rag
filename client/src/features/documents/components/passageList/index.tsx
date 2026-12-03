import { Box, Card, Link, Stack, Typography } from "@mui/material";

import { documentFileUrl } from "@/api";
import type { Passage } from "@/types";
import { Styled } from "@/styled";
import { formatPages } from "@/utils/format";

interface PassageListProps {
  documentId: number;
  passages: Passage[];
}

export function PassageList({ documentId, passages }: PassageListProps) {
  return (
    <Stack component="ol" spacing={2} sx={{ listStyle: "none", p: 0, m: 0 }}>
      {passages.map((passage) => (
        <Card
          component="li"
          key={passage.ordinal}
          aria-label={`Passage ${passage.ordinal + 1}`}
          sx={{ p: 2.5 }}
        >
          <Stack direction="row" spacing={1.5} sx={{ alignItems: "baseline", mb: 1 }}>
            <Typography variant="caption" sx={[Styled.Mono, { color: "text.disabled" }]}>
              #{passage.ordinal + 1}
            </Typography>
            <Link
              href={documentFileUrl(documentId, passage.page_start)}
              target="_blank"
              rel="noreferrer"
              underline="hover"
              variant="body2"
              sx={{ fontWeight: 600 }}
            >
              {formatPages(passage.page_start, passage.page_end)}
            </Link>
            <Box sx={{ flex: 1 }} />
            <Typography variant="caption" sx={[Styled.Mono, { color: "text.disabled" }]}>
              {passage.text.length} chars
            </Typography>
          </Stack>
          <Typography variant="body2" sx={{ whiteSpace: "pre-wrap", textWrap: "pretty" }}>
            {passage.text}
          </Typography>
        </Card>
      ))}
    </Stack>
  );
}
